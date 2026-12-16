# Night Relay · 夜行

Open **Night Relay.html** in Chrome or Edge with WebGL 2 and hardware acceleration enabled. It runs offline and contains the entire game. The game starts muted. The main menu speaker and Motion Studio share the same sound setting.

## Last train

Tail the courier to Kasumi Station. This is one short mission through three sections of a shopping street. Watch for seven turns along the way.

- Walk with WASD or the arrow keys. Hold Shift to run. Touch controls appear on touch devices.
- Try to stay 6–13 metres behind the courier for a better close-tail result. The gap is measured along the street.
- When the courier stops, stand within 3 metres on the approach side of a striped barrier and hold Space. Once clear, release Space and step sideways into the street. Another option is to fall back to 16 metres before the courier looks back.
- If the gap grows beyond 21 metres, catch up within five seconds. You lose if suspicion reaches 100% or you pass the courier.
- Press Escape to pause, resume or leave the editor. The pause menu includes restart and exit.

## Characters

Select Agent or Courier, enter a call sign, and change the hairstyle and jacket. Click **＋ Portrait** to load a front-facing JPG, PNG or WebP you have permission to use. Adjust zoom and position until the features line up. Drag the model to see the fit from different angles. Use **Use visor** to remove the portrait.

Each role uses one photo as a texture on a curved, stylized face. The head shape is fixed. Photos and settings stay in memory for this session and disappear when you reload. The game makes no network requests.

## Motion studio

Press **M** on the main menu to enter directly. A successful pursuit also opens the studio before the mission report. The studio uses two anonymous, adult-proportioned mannequins. It does not import portraits, names or other character settings.

Choose **Enable sound** or press **V** in the studio. The mixer has four sliders for the teal voice, amber voice, movement effects and Mandarin dialogue. A new pose plays one line from the Taipei project's existing synthesized dialogue. Use **Replay dialogue** in the mixer to hear it again. Spoken lines take priority over breathing and reactions. Rustles and contact sounds follow the motion throughout. Each nonverbal voice stays with its mannequin when you swap roles. All audio is bundled or synthesized offline.

Pose and intensity affect cue placement and volume. Speed changes the rhythm while keeping vocal pitch independent. Pause, timeline scrubbing and rest silence the studio. Rain fades out on entry and returns on exit when sound is enabled.

- **1–6** select Hand hold, Embrace, Seated, Reclined, Supported or Kneeling.
- Choose intensity, then use the wheel over the stage or **+ / −** for playback speed. Motion A/B adjusts hand placement. Lean in and Swap roles change the pose.
- **A** toggles automatic progression. **Space** pauses or resumes. Drag the playback slider to inspect a phase. **R** restarts the loop. Finish settles the performers. Replay starts again.
- Drag the viewport to orbit, select a camera preset or adjust zoom. **Esc** returns to the menu in preview or displays your mission report after a win.

### Replacing the mannequin renderer

`motion.js` computes the animation independently of the display meshes. The optional third argument of `createStage(renderer, leave, createRig)` is a factory with signature `createRig(scene, color, shadowMaterial) => paint(joints)`. It runs once per actor. The returned function receives fresh Three.js vectors in world-space metres each frame. The stage uses Y up, X along the action and Z across the body. Left and right labels are anatomical.

The landmarks are hips, spine, chest, neck, head and nose, plus left and right Hip, Knee, Ankle, Toe, Shoulder, Elbow and Wrist. For instance, `leftElbow` and `leftWrist` define the forearm direction. Map directions through the parent bone's inverse world rotation and the target model's bind pose. Re-solve contacts for different limb proportions. The default renderer uses rigid segments. No skinned model importer, face animation, automatic bone mapping or twist reconstruction is included.

See `SceneReference.md` for the reference scope and differences.

## Native Unreal preview

The separate Taipei Night Relay project uses Unreal Engine 5.6. Open `Unreal/PreviewDuet.cmd` in that project, or press **D** on its title screen. Its seven positions include a side-lying variant. The browser studio keeps its original six. Browser and native saves are independent.

- Use **1–7** or **← / →** to switch poses, **↑ / ↓** or scroll for pace, **B** for motion A/B and **X** to swap roles.
- **A** starts automatic progression. **F** toggles rest. **P** or **Space** pauses. **V** replays dialogue. **M** mutes all scene audio.
- **Q / E** orbit, **W / S** tilt, **− / +** zoom and **C** resets the camera. **Enter** leaves the scene.
- After building the native project, run `node inspect-duet.cjs "path/to/Unreal"` for an offscreen preview on Windows. Set `UE56_ROOT` if your engine is installed outside `D:/Epic Games/UE_5.6`. The check starts Unreal, captures seven PNG files in Saved and checks Blueprint targets and audio component activity. Pass a previous log path as the next argument to check existing captures without opening Unreal.
- Run `node duet-test.cjs "path/to/Unreal"` to check all motion samples, dialogue and generated cues.
- Run `node export-duet.cjs "path/to/Unreal"` to rebuild `Content/Relay/Duet3D.bin` in an existing NightRelay project. Rebuild the Unreal module after C++ changes. The archive includes the native project's source, materials, default street cast and offline scene assets. Building it requires Unreal Engine 5.6 with its project plugins and a C++ toolchain.

## Source

The bundled HTML is ready to play. For development, install Node and run `npm ci` followed by `npm run build` in this folder. The build embeds the Three.js license. Browser tests require a local Chrome installation.

- `shell.html` contains the menus, controls and HUD.
- `main.js` controls the mission, cameras, audio and editor.
- `studio-audio.js` synthesizes the studio mix and triggers cues from motion phase. `audio-test.cjs` checks the mixed output and individual channels in Chrome.
- `actor.js` builds and animates both characters.
- `city.js` creates the storefront atlas, scenery, rain and planar reflections.
- `npm test` rebuilds the single file, tests the menus and portrait workflow in Chrome with a synthetic image, and simulates winning and losing at two time steps. It also checks limb lengths, basic clearances, pose selection, playback and the mission handoff.
- `node preview.cjs` captures the menu, studio and mission as JPEGs.

