import { useEffect } from "react";

const LAUNCHER_URL =
  process.env.NEXT_PUBLIC_LAUNCHER_URL ?? "http://127.0.0.1:8799";

/**
 * Tells the local launcher (see /launcher) that this tab is open, and when it
 * closes, so it can shut the app and Anki down. Silent no-op when there is no
 * launcher, e.g. when the app is hosted online.
 */
export function useLauncherPresence() {
  useEffect(() => {
    const id = crypto.randomUUID();

    function ping(state: "open" | "closed") {
      // no-cors: we never read the answer, and it is sent even while the
      // page is unloading (keepalive).
      fetch(`${LAUNCHER_URL}/ping?id=${id}&state=${state}`, {
        mode: "no-cors",
        keepalive: true,
      }).catch(() => {});
    }

    ping("open");
    const timer = window.setInterval(() => ping("open"), 5000);
    const onClose = () => ping("closed");

    window.addEventListener("pagehide", onClose);

    return () => {
      window.clearInterval(timer);
      window.removeEventListener("pagehide", onClose);
      onClose();
    };
  }, []);
}
