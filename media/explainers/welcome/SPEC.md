# The Welcome film: why it looks as it does

The first thing a new person sees, beside the three steps of the welcome. It shows the app's whole loop in about 80 s,
on the real app, and ends on the brand.

## The story

One film made from start to finish, in the order a person meets it:

1. **Hook** (6.4 s): the Library fills the frame, then settles into a window as the first words arrive. "Films you love,
   cut into scenes."
2. **Add** (14.4 s): a folder of films comes in and the film is cut into scenes.
3. **Study** (8.4 s): one scene opened. What is on screen, how it moves, how to make it.
4. **Keep** (7.5 s): the scene goes into a collection.
5. **Lay out** (10.2 s): New film, a scene borrowed from the Library for each beat.
6. **Build** (12.2 s): the film being made, Planning, then Building scene by scene, then playing.
7. **Beside** (6.2 s): the film's scene beside the one it borrows, in step.
8. **Note** (9.2 s): a click on the picture, a note typed, sent to the AI.
9. **Export** (5.0 s): Export, and the render starts.
10. **End card** (4.4 s): the Spliced lockup, "Study it. Name it. Make it."

## The frame

- 1920 by 1080 at 30 fps, encoded to 1280 by 720 for the app (H.264 CRF 26, AAC 112 kbps, under 4 MB: the browser
  test holds it there).
- The app sits in a 1440 by 810 window (its real size, so 1:1 with the footage), 240 px from the left and 236 px from the
  top, corners 14 px, a 1 px line at 9% white and a deep shadow. The background is near black (`#0B0B0C`) with a faint
  lift at the bottom.
- The words sit above the window, centred, 64 px from the top: the line in Inter 700 at 64 px, white, tracking -0.035em;
  the line under it in Inter 400 at 30 px, `#9C9CA3`. One idea each, plain words, short sentences.
- Volt (`#DFFF1A`) only on the click rings, as in the app (focus and selection).

## Motion

- Inside the window a camera eases to the part of the screen each take marked (power3.inOut, 0.8 s, never past 2.4x),
  so the action is always large enough to read at 1280 wide.
- The cursor is the real pointer's path, eased between samples (power2.inOut), with a press (scale 0.82 for 80 ms) and a
  volt ring on each click.
- Scenes overlap by 0.4 s: the next window fades up from 98.5% over the last. Words enter with a 22 px rise and a blur
  to sharp, 0.1 s apart.
- The hook opens with the app filling the frame and shrinks it into the window over 1 s, so the first thing seen is the
  app itself, not a title.
- The end card: the lockup scales from 92% out of a blur, then the three short sentences, 0.5 s apart, on the beats.

## Sound

- The example film's score (`starter/films/splice-explainer/public/audio/score-deep-techno.mp3`, 120 BPM), cut on
  its bar lines: 0 to 32 s, 0 to 28 s, then 16 s to the end, so its final hit lands on the end card at 76 s.
- About -14.5 LUFS, true peak below -2.5 dBFS.
- The kit's own UI sounds on what happens in the picture: a click on each real click (three sounds in turn, so a run
  of clicks doesn't drill), a run of keys while typing, a soft whip on the two cuts that change place.

## Not in it

- No real film, no real company: the library is the made-up "Plan it together" and the film is Acme's spring launch.
- No Home view (it is Pro's), no settings, no setup.
- No narration and no captions beyond the words above the window: the welcome plays muted until the person turns the
  sound on.
