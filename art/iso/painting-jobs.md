# Campfire pictures

This folder is shared by two Claude sessions. One works on the game: it writes the jobs and turns the results into game art. You make the pictures with Nano Banana in the user's browser.

## Jobs

Each folder in `jobs` is one picture. Do them in order of their number.

- `1-*.png`, `2-*.png`: pictures to upload, in this order.
- `prompt.txt`: the text to send, word for word.
- `result.png`: the finished picture. A job that has one is done, so skip it.
- `again.txt`: if present, the last result was rejected. It says what to change. Make a new one and save it as `result-2.png`, then `result-3.png`. Skip the job if there are already as many new results as requests in `again.txt`.

## The next job

The jobs are tiles of larger scenes, and each one needs the finished picture before it. So after every picture, run this. It checks the picture, takes it over and writes the next job:

    COMMAND

(If it starts with `MSYS_NO_PATHCONV=1`, leave that out in PowerShell.) Then do what it prints:

- `Next job: ...` or `Still open: ...`: make that picture, then run it again.
- `Stop: ...`: tell the user and wait.
- `Nothing left to do`: the scene is finished. Show the user the picture it names, `work/NAME/so-far-large.png`, and ask which scene to start next. Start it by adding its name, for example `next.py inn`. Never start one on your own.

Do not change anything in `work`.

## Making a picture

1. Use the Chrome tools in the user's own Chrome. If they are missing, ask the user to type `@browser`.
2. Open https://gemini.google.com in a new tab. Start a new chat for every job, so that earlier pictures do not influence it.
3. Choose image creation with Nano Banana, aspect ratio 16:9 and the largest size offered, unless `prompt.txt` says otherwise.
4. Upload the pictures in order. If you cannot attach files yourself, open the job folder for the user and ask them to drag the pictures in, then go on.
5. Send the prompt once and wait until the picture is finished.
6. Download the full-size picture with the page's download button. Never take a screenshot of it, and do not change, crop or resize it.
7. Move the new file from Downloads to the job folder under the right name. If it is a JPEG, keep its real extension: `result.jpg`. Take only the file you just downloaded.
8. Look at it. Note in `log.md` the job, the date, the size in pixels and anything clearly wrong, such as a moved tent or added people. Do not repeat a job on your own because of its looks.

## Rules

- One picture at a time. Do only the jobs that are in the folder.
- Stop and tell the user when there is a sign-in page, a CAPTCHA, a usage limit, a question about payment, or a refusal. Never buy anything, change account settings or work around a limit.
- Do not open the user's other chats or tabs.
- Do not edit prompts or source pictures. If a prompt does not work, say so in `log.md`.
- After the last open job, or when you have to stop, tell the user which ones are done, so that they can tell the other session.
