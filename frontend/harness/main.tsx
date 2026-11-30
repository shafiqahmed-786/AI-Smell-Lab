import { createRoot } from "react-dom/client";
import { AppShell } from "@/components/layout/AppShell";
import { ThemeProvider } from "@/providers/ThemeProvider";
import { ToastProvider } from "@/providers/ToastProvider";
import { usePath } from "./shims/router-store";
import { routes } from "./routes.generated";

function Router() {
  const p = usePath().replace(/\/+$/, "") || "/";
  const Page = routes[p];
  return Page ? <Page /> : <p className="py-20 text-center text-ink2">404 — no such page: {p}</p>;
}

createRoot(document.getElementById("root") as HTMLElement).render(
  <ThemeProvider><ToastProvider><AppShell><Router /></AppShell></ToastProvider></ThemeProvider>,
);
