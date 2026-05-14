import { useState } from "react";
import { Bot, Database, MessageSquare, Paintbrush, Settings2, ShieldAlert, Sparkles } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";
import { ChatPage } from "./pages/ChatPage";
import { DeletePage } from "./pages/DeletePage";
import { ImportPage } from "./pages/ImportPage";
import { ProviderPage } from "./pages/ProviderPage";
import { StylePage } from "./pages/StylePage";
import { WikiPage } from "./pages/WikiPage";

const tabs = ["Provider", "Import", "Wiki", "Style", "Chat", "Delete"] as const;

type Tab = (typeof tabs)[number];

const tabIcons = {
  Provider: Settings2,
  Import: Database,
  Wiki: Sparkles,
  Style: Paintbrush,
  Chat: MessageSquare,
  Delete: ShieldAlert
};

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("Provider");

  return (
    <main className="app-frame">
      <aside className="sidebar" aria-label="PersonaForge navigation">
        <div className="brand">
          <span className="brand-mark">
            <Bot size={22} aria-hidden="true" />
          </span>
          <div>
            <p className="brand-title">PersonaForge</p>
            <p className="brand-subtitle">Local-first persona lab</p>
          </div>
        </div>

        <nav className="sidebar-tabs" role="tablist" aria-label="PersonaForge workflow">
          {tabs.map((tab) => {
            const Icon = tabIcons[tab];
            return (
              <button
                key={tab}
                role="tab"
                aria-selected={activeTab === tab}
                className={cn("sidebar-tab", activeTab === tab && "sidebar-tab-active")}
                onClick={() => setActiveTab(tab)}
                type="button"
              >
                <Icon size={17} aria-hidden="true" />
                {tab}
              </button>
            );
          })}
        </nav>

        <div className="sidebar-footer">
          <ThemeToggle />
        </div>
      </aside>

      <section className="workspace" role="tabpanel">
        <div className="workspace-inner">
          {activeTab === "Provider" ? <ProviderPage /> : null}
          {activeTab === "Import" ? <ImportPage /> : null}
          {activeTab === "Wiki" ? <WikiPage /> : null}
          {activeTab === "Style" ? <StylePage /> : null}
          {activeTab === "Chat" ? <ChatPage /> : null}
          {activeTab === "Delete" ? <DeletePage /> : null}
          {activeTab !== "Provider" &&
          activeTab !== "Import" &&
          activeTab !== "Wiki" &&
          activeTab !== "Style" &&
          activeTab !== "Chat" &&
          activeTab !== "Delete" ? (
            <div className="page">
              <h1 className="page-title">{activeTab}</h1>
            </div>
          ) : null}
        </div>
      </section>
    </main>
  );
}
