# HERO 0.0.24 — Native Motion Reconstruction
Requires HERO 0.0.23. Install through Patch Manager, then stop and restart Godot.
Development > Native Motion Lab. Nine original clips, source-root/legacy A/B,
full-body and boot views, 0.1×–1× speed, pause, replay, frame scrubbing.
Raw parent-local rotations use the existing 586-clip archive. For nine selected
clips, horizontal root coordinates and football extension touch frames are
recovered from shir4608/League-Soccer commit 087414cde936c3e26ed0b8c244d9d85425ec5657.
Native x,y,z -> Godot x,z,-y; 100 Hz. Source root is preview only; ball marker
is authored touch location, not simulated ball movement. Sole height and
toe displacement are measurements, not proof of planted-foot locking.
Source mode keeps one initial ground offset without IK or per-frame corrections.
Legacy mode uses the existing HERO sampling and ground correction.
The original C++ engine also builds position caches, selects/interrupts clips,
smooths animation transitions and handles football touches with gameplay state;
these systems are not transplanted here. Only the isolated lab is changed.
No match, career, Hype, save, ball, Flick, or existing asset/rig changes.
Upstream source files are Apache-2.0; see assets/UPSTREAM-LICENSE.txt.
