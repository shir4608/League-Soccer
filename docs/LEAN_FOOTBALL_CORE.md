# Lean Football Core — shared roadmap
Baseline: native build #6, commit fd7713a6d55a9bfc3bff3703406309117f306267, run 49072060432.
Horizon and Soccer Hype are separate products using a shared, versioned football core. Preserve AI, physics, tactics, animation selection and match rules. No changes to stable projects until tested.

## Milestones and gates
1. Embedded load probe: independent Godot APK, ARM64, original library loads with RTLD_NOW, required ABI symbols found. No simulation started. Confirm on Android with external companion stopped/uninstalled.
2. Lifecycle: isolate SDL Android bootstrap and global working directory; explicit asset root, init/start/stop, safe thread ownership, no process exit or app-wide SDL shutdown; validate repeat matches, background/resume, and errors. Compare baseline.
3. Simulation: use in-memory snapshots; 22 players, ball, score, clock; real full match and repeat start/stop. Versioned API. No UDP required in final product. Keep companion as optional diagnostic.
4. Lean assets: measure APK, installed files, native code, CPU/RAM/thermal; remove only verified unused assets and dependencies; compare football behavior and match event statistics. Test 16 KB ELF and APK alignment; arm64 minimum API 28 is provisional. No hard size target without measurement.
5. Pose and event bus: real native skeleton (13 bones), time-aligned with state; bounded event queue with IDs/time/type/location/intensity for ball contacts, posts, whistle, net, goals; Godot owns audio, visuals, commentary. Compact sound samples, crowd by stadium tier.
6. Shared tuning interface: expose validated configuration without recompiling; no tuning that unintentionally changes AI behavior. Player controls and input/lifecycle tests.
7. Integrate both products; independent renderer/UX, career save version/migration, shared tests and source library; automated APK builds, persistent developer signing via secret-managed key, later release signing, offline-first, adaptive graphics, device matrix. Do not hard-code private keys.

## Current gate
Load-only APK deliberately excludes engine assets and does not invoke SDL_main. Native ABI presence is not proof that SDL works in the Godot process. Android install/run is required. Existing Build #6 contains all original runtime files; source tree inventory is not compressed size. Current lab uses Godot 4.6 stable + compatible godot-cpp 4.3 API baseline, Android arm64. Debug signing is temporary until a private persistent key is provisioned. 
