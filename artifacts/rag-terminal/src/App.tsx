import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useAppStore } from "./store/appStore";
import { TopBar } from "./components/TopBar";
import { Sidebar } from "./components/Sidebar";
import { ChatPage } from "./pages/ChatPage";
import { DocumentsPage } from "./pages/DocumentsPage";
import { WikiPage } from "./pages/WikiPage";
import { SettingsPage } from "./pages/SettingsPage";
import { AnalyticsPage } from "./pages/AnalyticsPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
    },
  },
});

function AppShell() {
  const { page } = useAppStore();

  const renderPage = () => {
    switch (page) {
      case "chat":      return <ChatPage />;
      case "documents": return <DocumentsPage />;
      case "wiki":      return <WikiPage />;
      case "analytics": return <AnalyticsPage />;
      case "settings":  return <SettingsPage />;
      default:          return <ChatPage />;
    }
  };

  return (
    <div className="h-screen w-screen flex flex-col overflow-hidden bg-background text-foreground">
      {/* Subtle scanline overlay */}
      <div className="scanlines" aria-hidden="true" />

      {/* Top status bar */}
      <TopBar />

      {/* Main content area */}
      <div className="flex flex-1 min-h-0 overflow-hidden">
        <Sidebar />
        <main className="flex flex-1 flex-col min-h-0 min-w-0 overflow-hidden">
          {renderPage()}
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
