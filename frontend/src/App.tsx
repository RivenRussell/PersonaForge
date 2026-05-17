import { useState } from "react";
import { Bot, MessageSquare, Settings2, Sparkles, Users } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { cn } from "@/lib/utils";
import { ChatPage } from "./pages/ChatPage";
import { KnowledgePage } from "./pages/KnowledgePage";
import { PersonaPage } from "./pages/PersonaPage";
import { SettingsPage } from "./pages/SettingsPage";

const tabs = ["聊天", "人物画像管理", "知识库管理", "设置"] as const;

type Tab = (typeof tabs)[number];

const tabIcons = {
  聊天: MessageSquare,
  人物画像管理: Users,
  知识库管理: Sparkles,
  设置: Settings2
};

export default function App() {
  const [activeTab, setActiveTab] = useState<Tab>("聊天");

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
          {activeTab === "聊天" ? <ChatPage /> : null}
          {activeTab === "人物画像管理" ? <PersonaPage /> : null}
          {activeTab === "知识库管理" ? <KnowledgePage /> : null}
          {activeTab === "设置" ? <SettingsPage /> : null}
        </div>
      </section>
    </main>
  );
}
