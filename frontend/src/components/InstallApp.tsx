"use client";
import { useEffect, useState } from "react";

type InstallPrompt = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };

export function InstallApp() {
  const [prompt, setPrompt] = useState<InstallPrompt | null>(null);
  const [installed, setInstalled] = useState(false);
  useEffect(() => {
    setInstalled(window.matchMedia("(display-mode: standalone)").matches || (navigator as Navigator & { standalone?: boolean }).standalone === true);
    const available = () => setPrompt(((window as Window & { kansoInstallPrompt?: Event }).kansoInstallPrompt as InstallPrompt) || null);
    const done = () => { setInstalled(true); setPrompt(null); };
    available();
    window.addEventListener("kanso-install-ready", available);
    window.addEventListener("appinstalled", done);
    return () => { window.removeEventListener("kanso-install-ready", available); window.removeEventListener("appinstalled", done); };
  }, []);
  return <section className="k-card mt-6 p-gutter-lg">
    <h2 className="text-title-lg">Install Kanso on your phone</h2>
    {installed ? <p className="mt-2 text-body-md">Kanso is already open as an installed app.</p> : <>
      <p className="mt-2 text-body-md text-light-on-surface-variant dark:text-dark-on-surface-variant">Open this site on your phone using a secure HTTPS address. On iPhone, use Safari → Share → Add to Home Screen. On Android, use your browser menu → Install app or Add to Home screen.</p>
      {prompt && <button type="button" className="k-btn-primary mt-4" onClick={async () => { await prompt.prompt(); await prompt.userChoice; delete (window as Window & { kansoInstallPrompt?: Event }).kansoInstallPrompt; setPrompt(null); }}>Install app</button>}
      <p className="mt-2 text-body-sm text-light-on-surface-variant dark:text-dark-on-surface-variant">This is an installable web app; it needs a reachable running server and does not work fully offline.</p>
    </>}
  </section>;
}
