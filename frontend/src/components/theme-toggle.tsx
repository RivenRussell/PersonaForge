import { Laptop, Moon, Palette, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type Theme = "light" | "dark" | "system";

const storageKey = "personaforge-theme";

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => readStoredTheme());
  const [open, setOpen] = useState(false);

  useEffect(() => {
    applyTheme(theme);
    localStorage.setItem(storageKey, theme);
  }, [theme]);

  return (
    <div className="theme-toggle">
      <Button
        type="button"
        variant="outline"
        className="w-full justify-between"
        aria-expanded={open}
        onClick={() => setOpen((current) => !current)}
      >
        <span className="inline-flex items-center gap-2">
          <Palette size={16} aria-hidden="true" />
          Theme
        </span>
        <span className="text-xs text-muted-foreground capitalize">{theme}</span>
      </Button>
      {open ? (
        <div className="theme-menu" aria-label="Theme options">
          <ThemeOption label="Light" active={theme === "light"} onClick={() => setThemeAndClose("light")} />
          <ThemeOption label="Dark" active={theme === "dark"} onClick={() => setThemeAndClose("dark")} />
          <ThemeOption label="System" active={theme === "system"} onClick={() => setThemeAndClose("system")} />
        </div>
      ) : null}
    </div>
  );

  function setThemeAndClose(nextTheme: Theme) {
    setTheme(nextTheme);
    setOpen(false);
  }
}

function ThemeOption({ label, active, onClick }: { label: ThemeLabel; active: boolean; onClick: () => void }) {
  const Icon = label === "Light" ? Sun : label === "Dark" ? Moon : Laptop;
  return (
    <button
      type="button"
      className={cn("theme-option", active && "theme-option-active")}
      aria-pressed={active}
      onClick={onClick}
    >
      <Icon size={15} aria-hidden="true" />
      {label}
    </button>
  );
}

type ThemeLabel = "Light" | "Dark" | "System";

function readStoredTheme(): Theme {
  const value = localStorage.getItem(storageKey);
  return value === "light" || value === "dark" || value === "system" ? value : "system";
}

function applyTheme(theme: Theme) {
  const root = document.documentElement;
  const systemDark =
    typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches;
  root.classList.toggle("dark", theme === "dark" || (theme === "system" && systemDark));
}
