import { useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAppStore } from "./store/appStore";
import { TopBar } from "./components/TopBar";
import { Sidebar } from "./components/Sidebar";
import { ChatPage } from "./pages/ChatPage";
import { DataSourcePage } from "./pages/DataSourcePage";
import { SettingsPage } from "./pages/SettingsPage";

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 10_000 } },
});

function AppShell() {
  const { currentView, mainTheme, accentTheme, fontTheme, customAccentHsl } = useAppStore();

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", mainTheme);
    document.documentElement.setAttribute("data-font", fontTheme ?? "inter");
    if (accentTheme === "custom" && customAccentHsl) {
      document.documentElement.style.setProperty("--primary", customAccentHsl);
      const parts = customAccentHsl.split(/[\s%]+/).map(Number);
      const [h, s, l] = parts;
      document.documentElement.style.setProperty("--primary-hover", `${h} ${s}% ${Math.min(l + 8, 92)}%`);
      document.documentElement.style.setProperty("--ring", `${h} ${s}% ${Math.min(l + 10, 92)}% / .35`);
    } else {
      document.documentElement.setAttribute("data-accent", accentTheme);
      document.documentElement.style.removeProperty("--primary");
      document.documentElement.style.removeProperty("--primary-hover");
      document.documentElement.style.removeProperty("--ring");
    }
  }, [mainTheme, accentTheme, fontTheme, customAccentHsl]);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh", overflow: "hidden" }}>
      <TopBar />
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        <Sidebar />
        <main style={{ flex: 1, overflow: "hidden", display: "flex", flexDirection: "column" }}>
          {currentView === "chat" && <ChatPage />}
          {currentView === "knowledge" && <DataSourcePage />}
          {currentView === "settings" && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AppShell />
    </QueryClientProvider>
  );
}
