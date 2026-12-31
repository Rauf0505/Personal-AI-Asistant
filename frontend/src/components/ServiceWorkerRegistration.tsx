"use client";
import { useEffect } from "react";

export function ServiceWorkerRegistration() {
  useEffect(() => {
    const captureInstall = (event: Event) => {
      event.preventDefault();
      (window as Window & { kansoInstallPrompt?: Event }).kansoInstallPrompt = event;
      window.dispatchEvent(new Event("kanso-install-ready"));
    };
    window.addEventListener("beforeinstallprompt", captureInstall);
    if (process.env.NODE_ENV === "production" && "serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    } else if ("serviceWorker" in navigator) {
      // A production worker left on localhost can otherwise serve stale dev assets.
      navigator.serviceWorker.getRegistration("/").then(async (registration) => {
        if (!registration) return;
        await registration.unregister();
        if ("caches" in window) await caches.delete("kanso-ai-v1");
        if (navigator.serviceWorker.controller) window.location.reload();
      }).catch(() => {});
    }
    return () => window.removeEventListener("beforeinstallprompt", captureInstall);
  }, []);
  return null;
}
