# Visual Metaphor Selection & Independent Visual Director Review

> **Core Principle**: Select visuals for **what the viewer needs to understand** (the underlying engineering mechanism and cause-and-effect), NOT literal wording from the narration (e.g. choosing hydraulic compression just because the script says「頻寬瞬間腰斬」).

---

## 1. Visual Representation Hierarchy (Priority 1 → 5)

Always prefer the highest-priority representation that can show the mechanism clearly:

| Priority | Representation | Example |
| :---: | :--- | :--- |
| **1** | **Real-world demonstration** | Laptop playing music and joining a Teams/Discord meeting |
| **2** | **Actual mechanism visualization** | Animated audio transmission directions (A2DP stereo vs HFP 2-way) |
| **3** | **Engineering cutaway** | Internal dual-mode radio chip, PCB traces, hinge antenna |
| **4** | **Familiar everyday analogy** | Highway traffic representing 2.4 GHz channel interference |
| **5** | **Abstract physical metaphor** | Hydraulic compression, gears, and water tanks (last resort only) |

Use abstract metaphors **only** when they make a genuinely invisible concept easier to grasp than the actual mechanism. When a Priority 1–3 representation can show the mechanism directly, always favor it.

---

## 2. Five Mandatory Pre-Scene Questions

Before creating or coding any technical scene, answer all five questions explicitly:

1. **What is the viewer supposed to learn?** (`viewerLearns`)
2. **What causes the phenomenon?** (`cause`)
3. **What physically or logically changes?** (`whatChanges`)
4. **Can the actual mechanism be demonstrated directly?** (`directMechanismPossible`: `true` / `false`)
5. **Can viewers understand the difference with the audio muted in 3 seconds?** (`silentComprehension3s`)

*Example (A2DP vs HFP)*: Answering these five questions immediately exposes the missing **microphone return path** in a hydraulic-compression metaphor.

---

## 3. Weighted Evaluation Rubric (0–10 per Criterion, Total 100%)

Generate **at least 3 competing visual concepts** per technical scene (real-world demonstration, actual engineering mechanism visualization, and familiar physical analogy) and score each from `0–10`:

| Criterion | Key | Weight |
| :--- | :--- | :---: |
| Technical accuracy | `technicalAccuracy` | **25%** |
| Intuitive comprehension | `intuitiveComprehension` | **20%** |
| Root-cause explanation | `rootCauseExplanation` | **20%** |
| Cause-and-effect visibility | `causeEffectVisibility` | **15%** |
| Real-world relevance | `realWorldRelevance` | **10%** |
| Visual attractiveness | `visualAttractiveness` | **10%** |

- **Reject** any candidate that omits a critical mechanism or creates a misleading technical interpretation (`misleadingOrOmitted: true`).
- **Select** the highest weighted-score non-misleading candidate.

### Worked Example — Scene 6 (A2DP vs HFP)

| Criterion | Hydraulic compression (Tier 5) | Two-lane highway (Tier 4) | Laptop ↔ Headphones (Tier 1–2) |
| :--- | :---: | :---: | :---: |
| Technical accuracy (25%) | 6 | 8 | **10** |
| Intuitive comprehension (20%) | 6 | 8 | **10** |
| Root-cause explanation (20%) | 3 | 8 | **10** |
| Cause-and-effect visibility (15%) | 5 | 9 | **10** |
| Real-world relevance (10%) | 3 | 7 | **10** |
| Visual attractiveness (10%) | 9 | 9 | **9** |
| **Weighted Score (/100)** | **52.5** | **81.5** | **99.0** |

*Unweighted editorial scores (7 criteria / 70): Hydraulic 37/70, Two-lane highway 57/70, Laptop ↔ Headphones 69/70.*

---

## 4. Preferred Representation Substitution Guide

| Topic | Weak Abstract Metaphor | Preferred Representation |
| :--- | :--- | :--- |
| Bluetooth interference | Pure frequency highway | Highway combined with actual frequency spectrum |
| Human body attenuation | Water-filled container | Human silhouette with phone in back pocket |
| Wi-Fi coexistence | Unlabeled conveyor belt | Shared antenna gate with synchronized transmission timeline |
| USB 3.0 interference | Generic electromagnetic sphere | Actual USB insertion beside radio card + rising noise spectrum |
| A2DP vs HFP | Hydraulic compression | Stereo playback versus two-way conversation (Laptop ↔ Headphones) |
| Android background suspension | Red locking ring | Phone screen turns off and playback stops |
| Battery consumption | Rotating Bluetooth cube | Continuous transmission versus intermittent BLE pulses |

---

## 5. Production Workflow & Independent Visual Director Review

```text
Narration
    ↓
Educational objective extraction
    ↓
Root-cause and mechanism analysis (5 mandatory questions)
    ↓
Generate 3 competing visual concepts
    ↓
Score (25/20/20/15/10/10) and select strongest concept
    ↓
Independent visual director critique (adversarial 2nd pass BEFORE coding)
    ↓
Storyboard generation (`storyboard.json` + `metaphor-check.mjs --strict`)
    ↓
Animation implementation
    ↓
Visual synchronization & collision QA (`readcheck.mjs` + `contact_sheet.png`)
    ↓
Final 1080p rendering
```

### Independent Visual Director Review (Pre-Coding Critique)
Before writing scene animation code, perform a **separate second evaluation pass** playing an adversarial Visual Director:
- Challenge whether the selected concept actually teaches the root cause (not just illustrates a metaphor word).
- Check if a higher-priority representation (Tier 1–3) could replace a Tier 4–5 analogy.
- Verify comparisons explicitly show: **what stays the same**, **what changes**, **why it changes**, and **what the user experiences**.
- Verify troubleshooting scenes demonstrate the **actual operation using recognizable hardware or UI**.
- Record `reviewerRole`, `challenge`, `alternativeProposed`, `verdict` (`"approved" | "revised" | "rejected"`), and `finalDecision`. Any `"rejected"` verdict blocks coding until redesigned.

---

## 6. `storyboard.json` `metaphorSelection` Schema

Validated automatically by `node explainer-video/core/render/metaphor-check.mjs <storyboard.json> --strict` (and automatically hooked into `readcheck.mjs` whenever `metaphorSelection` is present or `--require-metaphors` is passed):

```json
"metaphorSelection": {
  "educationalObjective": "Explain why opening a meeting app forces Bluetooth audio from A2DP stereo into HFP two-way call quality.",
  "mechanism": {
    "trigger": "A meeting app requests the headset microphone.",
    "stateChange": "Windows switches the Bluetooth link from unidirectional A2DP stereo to bidirectional HFP.",
    "consequence": "Audio drops from clear stereo music to narrowband call quality."
  },
  "fiveQuestions": {
    "viewerLearns": "A2DP and HFP are separate profiles with different channel directions and bandwidth.",
    "cause": "Activating the microphone forces a single Bluetooth link to carry both down- and uplink audio.",
    "whatChanges": "Directionality switches from 1-way stereo (L+R) to 2-way mono + mic return path.",
    "directMechanismPossible": true,
    "silentComprehension3s": "Viewers see L+R arrows switch to 1 voice arrow plus an orange mic return arrow."
  },
  "candidates": [
    {
      "name": "Hydraulic compression",
      "priorityTier": 5,
      "misleadingOrOmitted": true,
      "scores": {
        "technicalAccuracy": 6,
        "intuitiveComprehension": 6,
        "rootCauseExplanation": 3,
        "causeEffectVisibility": 5,
        "realWorldRelevance": 3,
        "visualAttractiveness": 9
      },
      "note": "Omits the microphone return path."
    },
    {
      "name": "Two-lane highway",
      "priorityTier": 4,
      "misleadingOrOmitted": false,
      "scores": {
        "technicalAccuracy": 8,
        "intuitiveComprehension": 8,
        "rootCauseExplanation": 8,
        "causeEffectVisibility": 9,
        "realWorldRelevance": 7,
        "visualAttractiveness": 9
      }
    },
    {
      "name": "Laptop ↔ Headphones",
      "priorityTier": 1,
      "misleadingOrOmitted": false,
      "scores": {
        "technicalAccuracy": 10,
        "intuitiveComprehension": 10,
        "rootCauseExplanation": 10,
        "causeEffectVisibility": 10,
        "realWorldRelevance": 10,
        "visualAttractiveness": 9
      }
    }
  ],
  "selectedConcept": "Laptop ↔ Headphones",
  "rejectedAlternatives": [
    "Hydraulic compression — hides the microphone return path and misleads viewers into thinking bandwidth is squeezed by magic.",
    "Two-lane highway — clearer than compression, but less immediately relatable than actual laptop and headset UI."
  ],
  "selectionRationale": "Direct real-world demonstration paired with animated directional audio arrows scores highest on accuracy, root cause, and silent comprehension.",
  "silentComprehensionPass": true,
  "directorCritique": {
    "reviewerRole": "Independent Visual Director",
    "challenge": "Does the split comparison clearly show what stays the same (the headset & laptop) versus what changes (audio direction + mic return path)?",
    "alternativeProposed": "Keep side-by-side A2DP vs HFP sockets anchored to the actual laptop and headset models.",
    "verdict": "approved",
    "finalDecision": "Proceed with Laptop ↔ Headphones stereo-vs-two-way visualization."
  }
}
```
