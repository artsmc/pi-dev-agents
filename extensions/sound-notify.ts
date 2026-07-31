// sound-notify: play a notification sound when the agent settles — the run is
// over, pi will not auto-continue (no retry/compaction/queued follow-up), and
// it is waiting on you. Disable per-shell with PI_SOUND_NOTIFY=0.
//
// Playback is fire-and-forget: a missing player must never stall or fail the
// pi event loop, so spawn errors are swallowed and nothing is awaited.
import { spawn } from "child_process";
import { existsSync, readFileSync } from "fs";

const WIN_POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe";
const WIN_WAV = "C:\\Windows\\Media\\Windows Notify System Generic.wav";
const MAC_AIFF = "/System/Library/Sounds/Glass.aiff";
const LINUX_OGA = "/usr/share/sounds/freedesktop/stereo/complete.oga";

// WSL has no audio device of its own — sound must route through a Windows
// binary. Env var is the cheap check; /proc/version covers WSL1 and old WSL2.
function isWsl(): boolean {
  if (process.env.WSL_DISTRO_NAME) return true;
  try {
    return /microsoft/i.test(readFileSync("/proc/version", "utf8"));
  } catch {
    return false;
  }
}

function fireAndForget(cmd: string, args: string[]): void {
  try {
    const child = spawn(cmd, args, { stdio: "ignore", detached: true });
    child.on("error", () => {});
    child.unref();
  } catch {
    // Best-effort only.
  }
}

function playSound(): void {
  if (isWsl() && existsSync(WIN_POWERSHELL)) {
    fireAndForget(WIN_POWERSHELL, [
      "-NoProfile",
      "-c",
      `(New-Object Media.SoundPlayer '${WIN_WAV}').PlaySync()`,
    ]);
    return;
  }
  if (process.platform === "darwin") {
    fireAndForget("afplay", [MAC_AIFF]);
    return;
  }
  if (existsSync(LINUX_OGA)) {
    fireAndForget("paplay", [LINUX_OGA]);
    return;
  }
  // Terminal bell as last resort — terminals map it to a system notification.
  process.stdout.write("\x07");
}

export default function (pi: any): void {
  pi.on("agent_settled", (_event: any, ctx: any) => {
    if (process.env.PI_SOUND_NOTIFY === "0") return;
    // Headless runs (print/JSON mode, benchmark harnesses) stay silent.
    if (ctx?.hasUI === false) return;
    playSound();
  });
}
