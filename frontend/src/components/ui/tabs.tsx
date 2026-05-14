import { forwardRef, type ButtonHTMLAttributes, type HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const Tabs = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => <div ref={ref} className={cn("ui-tabs", className)} {...props} />
);

Tabs.displayName = "Tabs";

export const TabsList = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => <div ref={ref} className={cn("ui-tabs-list", className)} {...props} />
);

TabsList.displayName = "TabsList";

type TabsTriggerProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  active?: boolean;
};

export const TabsTrigger = forwardRef<HTMLButtonElement, TabsTriggerProps>(
  ({ className, active = false, ...props }, ref) => (
    <button
      ref={ref}
      className={cn("ui-tabs-trigger", active && "ui-tabs-trigger-active", className)}
      aria-pressed={active}
      {...props}
    />
  )
);

TabsTrigger.displayName = "TabsTrigger";
