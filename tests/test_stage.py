"""Runs the drawing code of the simulation page in Chrome without a window. Skipped where Chrome is missing."""
import base64
import json
import re
import shutil
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path

import dashboard

WINDOWS = Path("/mnt/c/Program Files/Google/Chrome/Application/chrome.exe")
CHROME = next((path for name in ("google-chrome", "chromium", "chromium-browser", "chrome") if (path := shutil.which(name))),
              str(WINDOWS) if WINDOWS.is_file() and shutil.which("cmd.exe") else None)

PAGE = """<!DOCTYPE html><canvas width=1800 height=1452></canvas><pre id=result>nothing</pre>
<script src=/words.js></script><script src=/scene.js></script><script src=/effects.js></script>
<script src=/places.js></script><script src=/stage.js></script>
<script>
// The tests move the time forward themselves.
let clock=1000;performance.now=()=>clock;window.requestAnimationFrame=()=>0
const ctx=document.querySelector('canvas').getContext('2d'),found={}
const person=(name,more={})=>({name,location:'camp',health:100,illness:0,activity:{kind:'rest'},...more})
const state=(changes={})=>({minute:600,dark:false,festival:null,attack:null,quest:null,weather:null,traveler:null,
 characters:['Wizard','Knight','Cleric','Ranger'].map(n=>person(n,changes[n]))})
// Paint until everyone has arrived, or for two minutes.
const walk=()=>{let n=0;do{clock+=45;paintStage(clock)}while(++n<2700&&Object.values(campers).some(o=>o.way.length));return n}
const start=changes=>{campers={};painter=null;changeStage('camp',state(changes));showState(ctx,state(changes))}
const away=(a,b)=>Math.hypot(campers[a].at[0]-campers[b].at[0],campers[a].at[1]-campers[b].at[1])
const CASES={
 facing(){
  // Clockwise from the viewer: S SE E NE N NW W SW.
  return [[1,1],[1,0],[1,-1],[0,-1],[-1,-1],[-1,0],[-1,1],[0,1]].map(to=>facing([0,0],to))
 },
 walking(){
  start();const one=campers.knight,[x,y]=one.at;one.way=[[x-9,y-9]];one.from=one.left=null
  clock+=45;paintStage(clock);clock+=45;paintStage(clock);return {row:one.row,walks:one.walks}
 },
 leaving(){
  start();showState(ctx,state({Cleric:{location:'forest'}}))
  clock+=45;paintStage(clock);const during='cleric' in campers
  walk();return {during,after:'cleric' in campers,others:Object.keys(campers).sort()}
 },
 coming(){
  start({Ranger:{location:'forest'}});const before='ranger' in campers
  showState(ctx,state());const door=campers.ranger.at.join()===STAGE.entry[0].join()
  walk();return {before,door,arrived:campers.ranger.at.join()===placeFor('ranger',person('Ranger')).at.join()}
 },
 talking(){
  const idle={activity:null},far={activity:{kind:'train'}};start({Wizard:idle,Knight:far});const before=away('wizard','knight')
  showState(ctx,state({Wizard:{...idle,chatting:'Knight'},Knight:{...far,chatting:'Wizard'}}))
  walk();const during=away('wizard','knight'),mates=[campers.wizard.mate,campers.knight.mate]
  showState(ctx,state({Wizard:{activity:{kind:'rest'}},Knight:far}));clock+=CHAT+1000;paintStage(clock);walk()
  return {before,during,mates,after:away('wizard','knight')}
 },
 hiding(){
  const scared={Cleric:{activity:{kind:'hide behind',target:'Knight'}}};start(scared)
  showState(ctx,{...state(scared),attack:'raid',foe:'bandits'});walk()
  const far=n=>Math.hypot(campers[n].at[0]-RAIDED[0][0],campers[n].at[1]-RAIDED[0][1])
  return {near:away('cleric','knight'),behind:far('cleric')-far('knight')}
 }
}
addEventListener('load',()=>{
 for(const [name,run] of Object.entries(CASES))try{found[name]=run()}catch(e){found[name]={error:e.stack}}
 result.textContent='RESULT'+btoa(JSON.stringify(found))+'END'
})
</script>"""


class Handler(dashboard.Handler):
    def do_GET(self):
        return self.reply(PAGE.encode()) if self.path == "/test" else super().do_GET()

    def log_message(self, *_):
        pass


def profile_folder():
    """Windows Chrome needs its folder on a Windows drive."""
    if CHROME != str(WINDOWS):
        return None
    temp = subprocess.run(["cmd.exe", "/c", "echo %TEMP%"], capture_output=True, text=True, cwd="/mnt/c").stdout.strip()
    return subprocess.run(["wslpath", temp], capture_output=True, text=True).stdout.strip()


def windows(path):
    return subprocess.run(["wslpath", "-w", path], capture_output=True, text=True).stdout.strip() if CHROME == str(WINDOWS) else path


@unittest.skipUnless(CHROME, "needs Chrome")
class Stage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        server = dashboard.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        # Chrome closes connections without waiting when it is done.
        server.handle_error = lambda *_: None
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            page, tries = "", 0
            # Windows may take a moment to see a new port in WSL. Chrome then finds nobody there and prints nothing.
            while not page and tries < 5:
                tries += 1
                with tempfile.TemporaryDirectory(dir=profile_folder(), ignore_cleanup_errors=True) as folder:
                    page = subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir="+windows(folder),
                                           "--dump-dom", f"http://127.0.0.1:{server.server_port}/test"],
                                          capture_output=True, text=True, errors="replace", timeout=60).stdout
        finally:
            server.shutdown()
            server.server_close()
        found = re.search("RESULT(.*?)END", page)
        if not found:
            raise AssertionError("The page did not finish: " + page[-500:])
        cls.found = json.loads(base64.b64decode(found[1]))

    def result(self, name):
        found = self.found[name]
        self.assertNotIn("error", found, found)
        return found

    def test_faces_all_eight_directions(self):
        self.assertEqual(self.result("facing"), list(range(8)))

    def test_faces_where_they_walk(self):
        self.assertEqual(self.result("walking"), dict(row=4, walks=True))

    def test_whoever_leaves_walks_out_and_disappears(self):
        self.assertEqual(self.result("leaving"), dict(during=True, after=False, others=["knight", "ranger", "wizard"]))

    def test_whoever_comes_walks_in_from_the_path(self):
        self.assertEqual(self.result("coming"), dict(before=False, door=True, arrived=True))

    def test_talkers_stand_together_and_part_again(self):
        found = self.result("talking")
        self.assertEqual(found["mates"], ["knight", "wizard"])
        self.assertLess(found["during"], 15)
        self.assertGreater(found["before"], found["during"])
        self.assertGreater(found["after"], found["during"])

    def test_hides_on_the_far_side_of_a_friend(self):
        found = self.result("hiding")
        # All of the distance between them is away from the attackers.
        self.assertAlmostEqual(found["behind"], found["near"], 3)
        self.assertLess(found["near"], 15)


if __name__ == "__main__":
    unittest.main()
