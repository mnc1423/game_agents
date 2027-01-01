let audio, mix, hiss, soundPlace, stopSounds
const vary = (low,high) => low+Math.random()*(high-low)

function soundOn() {
  return audio && localStorage.simSound === 'on' && playing && !document.hidden
}

// A filtered puff of noise, or a single tone, with a soft attack and tail.
function voice(hz, volume, seconds, noise=false, delay=0, end=hz) {
  const start = audio.currentTime+delay
  const gain = audio.createGain()
  gain.connect(mix)
  gain.gain.setValueAtTime(0,start)
  gain.gain.linearRampToValueAtTime(volume,start+seconds*.15)
  gain.gain.exponentialRampToValueAtTime(.00001,start+seconds)
  const source = noise ? audio.createBufferSource() : audio.createOscillator()
  if (noise) {
    source.buffer = hiss
    const filter = audio.createBiquadFilter()
    filter.type = 'bandpass'
    filter.frequency.value = hz
    filter.Q.value = 1.5
    source.connect(filter).connect(gain)
  } else {
    source.frequency.setValueAtTime(hz,start)
    source.frequency.exponentialRampToValueAtTime(end,start+seconds)
    source.connect(gain)
  }
  if (noise) source.start(start,vary(0,1))
  else source.start(start)
  source.stop(start+seconds)
}

function momentCue() {
  if (soundOn()) voice(vary(460,540),.035,.48)
}

function surroundings() {
  if (!soundOn() || !shown) {
    if (stopSounds) stopSounds()
    soundPlace = null
    if (audio) audio.suspend().catch(()=>{})
    return
  }
  audio.resume().catch(()=>{})
  const rain = shown.weather === 'storm' && STAGES[stageName].outside
  const key = [stageName,shown.dark,rain,shown.attack].join()
  if (key === soundPlace) return
  if (stopSounds) stopSounds()
  soundPlace = key
  if (mix) {
    const old = mix
    old.gain.setTargetAtTime(0,audio.currentTime,.15)
    setTimeout(()=>old.disconnect(),900)
  }
  mix = audio.createGain()
  mix.gain.value = 0
  mix.gain.setTargetAtTime(.32,audio.currentTime,.2)
  mix.connect(audio.destination)
  const timers = []
  function repeat(seconds, play) {
    const index = timers.length
    function again() {
      if (!soundOn() || key !== soundPlace) return
      play()
      timers[index] = setTimeout(again,seconds*vary(750,1400))
    }
    again()
  }
  stopSounds = () => timers.forEach(clearTimeout)
  if (shown.attack) repeat(1.6,()=>voice(vary(88,102),.11,.55,false,0,47))
  if (stageName === 'inn') repeat(.18,()=>voice(vary(220,490),.09,vary(.4,1),true))
  if (!STAGES[stageName].outside) return
  if (rain) {
    repeat(.65,()=>voice(vary(1400,2600),.13,1.8,true))
    repeat(17,()=>voice(vary(60,100),.34,4,true,vary(2,5)))
  } else if (shown.dark) {
    repeat(2,()=>{
      const pitch = vary(3700,4300)
      for (let i=0;i<4;i++) voice(pitch,.012,.09,false,i*.12)
    })
  } else repeat(5,()=>voice(vary(1300,1800),.024,.25,false,vary(.2,2),vary(2000,2600)))
  if (stageName === 'camp' && shown.dark) repeat(.16,()=>voice(vary(450,2300),vary(.03,.14),vary(.03,.3),true))
}

function soundButton() {
  byId('sound').setAttribute('aria-pressed',localStorage.simSound === 'on')
}
function startSound() {
  if (!audio) {
    audio = new AudioContext()
    hiss = audio.createBuffer(1,6*audio.sampleRate,audio.sampleRate)
    const samples = hiss.getChannelData(0)
    for (let i=0;i<samples.length;i++) samples[i] = vary(-1,1)
  }
  surroundings()
}
