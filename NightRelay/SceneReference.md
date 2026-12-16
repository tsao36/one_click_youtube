# Scene entry and action dispatch

Static reference for the desktop build of Koikatsu Sunshine EX BetterRepack R8. The three paths below distinguish automatic NPC behavior, interactions in the world and the first animation after a scene switch.

## 1. Automatic NPC actions when the map becomes active

- `ActionGame.Cycle.MapMove` loads the NPCs, then calls `ActionScene.SetAllCharaActive(true)`. See the calls around lines 648–662 of the decompiled Cycle type.
- `ActionScene.SetAllCharaActive` restores the player or places them at the map spawn, then loops through the NPCs. The call around line 2119 is `npc4.AI.FirstAction()`.
- `ActionGame.Chara.AI.FirstAction` (0x06004F35) attempts to restore a saved result and checks whether the saved point and motion are still compatible. A missing or invalid result goes to `ActionGame.ActionControl.FirstAction(Heroine)` (0x060047E4). Time of day, available locations and character data can affect this selection. There is no single fixed first animation for every NPC.
- The assignment to `actResult.Value` notifies the subscriber around AI lines 408–418, which invokes `AI.Result`. During save restoration the initial lock can defer processing until `AI.LoadAfter` reissues the notification. `AI.ArrivalSet` handles arrival at a destination.

## 2. Interaction with a location or character

- `ActionGame.Point.ActionPoint.Start` (0x06004CA1) subscribes to collider entry and exit. For the player, it adds or removes the point from the interaction list and updates visual feedback. The update subscription around lines 1083–1097 checks availability, overlap, prompt visibility, input and loading state before invoking `ActionPoint.Execute` (0x06004C97). That method sets the busy flag and dispatches on the point type.
- The desktop input getter `ActionGame.ActionInput.get_isAction` (0x06004824) reads the right mouse button down edge.
- For a character interaction, the update subscription inside `ActionScene.Start` (0x06000ED9) checks the local functions `isUpdateCheck` and `GetAction`. An active point takes priority. An eligible character target goes to `ActionScene._SceneEvent` (0x06000EDA). It checks event timing and re-entry, sets busy flags, dispatches to a character-specific handler, and clears the flags on normal return. Other code can invoke `SceneEventAsync` directly.

## 3. First animation inside a separate interaction scene

- On branches that enter the H scene, `ActionScene.ChangeHCommon` (0x06000EE9) prepares shared context and waits for the scene lifecycle. `HScene.Start` (0x06001120) retrieves the shared data and loads HProc additively.
- `HSceneProc.Start` (0x0600150A) reads the requested action from `dataH.appoint`. Around line 1173 it requests the first animation via `LoadAnimationListInfo` (0x06001522) with the first-entry flag enabled, then calls `ChangeAnimator` (0x06001510) with camera reset enabled. The selector checks requested actions and available categories. The animator passes a motion change to the mode-specific handler.
- `HSceneProc.Update` (0x0600150B) checks the current mode index and calls the selected controller's `Proc()` around line 1421. This is the ongoing update, separate from initial motion selection.

## Night Relay integration point

In `main.js`, successful arrival calls `openStage()` once. The stage owns a separate scene, camera and two adult mannequins. Mission timing stops until the user selects Mission report. The M shortcut calls `openStage(true)` for direct preview. The preview returns to the main menu. Failure branches bypass the stage.

### Motion controls and differences

I checked the desktop assembly's `HSceneProc.Start`, `ChangeAnimator`, `Update`, the `HSonyu` and `HHoushi` mode handlers and `HFlag`. They select a controller and animation set, process inputs and animator states, vary playback through different loop stages, and handle stopping or replaying. The binary references animation data separate from those controller methods.

| Reference concept | Night Relay implementation |
| --- | --- |
| Initial animation selection | One opening hand hold selected in `MotionPlayer.reset` |
| Category and motion changes | Six original presets, per-pose prop and two hand placements, with a short fade when switching |
| Loop state and speed control | Synchronized idle, soft, strong and peak settings with a continuous wheel or slider multiplier |
| Mode-specific updates | One shared phase drives two joint maps from `samplePair`. Contact targets and limb angles depend on the selected pose |
| Automatic progression and ending | Three cycles per active intensity, then release, rest and optional replay |
| Camera reset | Four camera presets, manual orbit and zoom |

No game assets, decompiled source or sampled animation curves are included. Pose names, timing, interaction options and transitions are original. The six positions cover two mannequins. Night Relay synthesizes its own nonverbal voices and movement effects from the active motion phase. Other controller families, game-specific outcomes, gauges, accessory physics and detailed hand animation are outside this implementation. There is no frame-level parity measurement.

## Verification scope

Inspected `KoikatsuSunshine_Data/Managed/Assembly-CSharp.dll` with ILSpyCmd 8.2.0.7535. The SHA-256 digest is `D6A1FC24375FDC05165DFD268F524DF373A844EF43847DD5818E13B0C7DD9924`. In dnSpy, open this assembly and navigate by type and method or use the hexadecimal metadata tokens. Line numbers refer to individual decompiled types and may vary by viewer. The installed game was not launched. Runtime plugin patches may affect behavior.
