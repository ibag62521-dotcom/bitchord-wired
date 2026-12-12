# Playback route comparison

Use the same signed build, account, track IDs and source settings on the same Android device. Keep existing WireGuard settings unchanged. Run five cold plays per track in each explicitly selected route, restarting the app after switching network mode. Do not enable direct traffic automatically. Do not log keys, cookies, tokens, or proxy endpoints.

Compare `ITX audio resolve start` route, selected profile, resolver duration, `TIMING first audio`, HLS manifest verification, and temporary/confirmed failure. Disable optional addons for the YouTube-only comparison, then repeat with the same addon configuration. Test exlDC3I9zkw, vvt4lfjFxWM and a known playable control track. A failed official playback is not evidence that the app is broken. A successful unit build is not device validation.

SABR remains unsupported by the Media3 integration: do not enable it merely because the extractor offers it. HLS is an opt-in playback-only fallback in the phone service and requires real-device validation including segment playback and seeking. The 90-second resolver deadline is transient, not a permanent content refusal.
