# Meta Sound Collection: music and sound effects

Meta's free library at https://www.facebook.com/sound/collection has two tabs, **Tracks** and
**Sound Effects**. Any Facebook account can open it. Its license allows the audio only in videos
posted on Meta's apps (Instagram, Facebook, Threads, WhatsApp), **not TikTok or YouTube**. Say this
plainly before downloading, and keep the files in the user's project folder (`<project>/meta/`).
Never put them in this skill, a repo or a shared folder.

## Music styles

Offer these by name. All are instrumental beats with a clear drop, which the video needs: it puts
the quieter part under the first half and the drop on the top-model reveal. Tracks of 110-140 BPM
work best.

| Style | Search words on the Tracks tab |
|---|---|
| Techno (default) | techno, tech house, driving electronic |
| House / dance | house, dance, edm |
| Drum & bass | drum and bass, breakbeat |
| Synthwave / retro | synthwave, retro electronic, 80s |
| Trap / hip-hop | trap, hip hop instrumental |
| Cinematic electronic | epic electronic, cinematic, trailer |

The user can also name an artist, a track or a mood ("dark", "happy", "energetic").

## Sound-effect pack

Search these on the Sound Effects tab. The names are sorted into roles by `audio.py`, so keep the
file names as Meta gives them. Missing ones are fine: built-in sounds fill any empty role.

- whoosh: Doppler Whoosh 01, Doppler Whoosh 03, Doppler Whoosh 08, Doppler Whoosh 13, Swish Swish 01
- swell (list the biggest last): Stinger Subby Swell, Stinger Distorted Swell 01, Stinger Pulsing Build
- big hit on the drop: Drum Impact - Big 01
- impact: Dull Impact Hit, Drum Impact - Small 01
- glitch: Raspy Glitch, Synth Zap - Small 01
- shimmer: Shimmering Short, Chime 03
- pop: Pop Musical, Pop Tone, Synth Pop - Big 01
- tick: Speaker Switch 01

## Downloading with a browser (Claude in Chrome or another browser tool)

Only with the user's OK to use their browser and Facebook login. If the page shows a login form,
ask them to sign in themselves; never type their password.

1. Open https://www.facebook.com/sound/collection and pick the **Tracks** tab.
2. Search each word of the chosen style and collect the result rows. The search box is a React input:
   set its value with the native setter, then press Enter. In the page:

   ```js
   const inp = document.querySelector('input[placeholder*="Search for a vibe"]');  // Tracks tab
   // Sound Effects tab: 'input[placeholder*="Search for a sound"]'
   const setv = v => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(inp, v);
                       inp.dispatchEvent(new Event('input', {bubbles: true})); };
   window._rows = {};
   for (const term of ["techno", "tech house"]) {
     setv(term);
     inp.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true}));
     await new Promise(r => setTimeout(r, 2500));
     window._rows[term] = [...document.querySelectorAll('tr')].filter(r => r.querySelector('td')).map(r => {
       const a = r.querySelector('a[href*="sound/download"]');
       return r.innerText.replace(/\n+/g, ' | ') + ' #' + (a ? a.href.split('=').pop() : '');
     }).slice(0, 25);
   }
   ```

   Each row reads title | artist | length | genre ... #id. If a script call times out, read
   `window._rows` in a second call: the results are still there.
3. Pick 4-6 candidates: "(Instrumental)" versions when there is a choice, at least 20 s longer than
   the video, and no vocals over the main part.
4. Download **one at a time** by sending the tab to
   `https://lookaside.facebook.com/sound/download/?audio_resource_id=<id>` and waiting 3 s before the
   next. Chrome blocks several downloads started from one page, so don't click many links from a
   script. Files arrive in the Downloads folder as `<title>.mp4` (audio only).
5. Do the same on the **Sound Effects** tab for the pack above, matching each row's title exactly.
6. Move the files into `<project>/meta/music/` and `<project>/meta/sfx/`. Don't touch other files in
   Downloads.

Without a browser tool, send the user the link, the style's search words and the effect names, and
ask them to download a few tracks and the effects and drop them into the chat.

## Choosing the track

    <py> <skill>/scripts/build.py pick <project> <project>/meta/music/*

It tries each track as this video's music and ranks them: how big the drop is, how much louder the
music gets at the top-model reveal, silent gaps inside the part the video uses (a 1-2 s silence in
the middle of a slide sounds like a mistake), and whether the track has to loop or repeat its intro.
Use the top one unless it has `silent_gaps_in_video`; tell the user the first two or three so they
can switch. Then set in config.json:

    "music": "<project>/meta/music/<track>.mp4",
    "sfx": "<project>/meta/sfx"

For a TikTok or YouTube copy, render the same project a second time with `"music": "generate"` and
`"sfx": null` into another folder (copy stats.json and config.json): those sounds are the user's to
post anywhere.
