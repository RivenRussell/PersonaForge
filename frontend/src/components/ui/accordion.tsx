import {
  createContext,
  forwardRef,
  useContext,
  useMemo,
  useState,
  type ButtonHTMLAttributes,
  type HTMLAttributes,
  type ReactNode
} from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

type AccordionContextValue = {
  openValue: string | null;
  toggle: (value: string) => void;
};

const AccordionContext = createContext<AccordionContextValue | null>(null);
const AccordionItemContext = createContext<string | null>(null);

type AccordionProps = HTMLAttributes<HTMLDivElement> & {
  defaultValue?: string;
  children: ReactNode;
};

export function Accordion({ className, defaultValue, children, ...props }: AccordionProps) {
  const [openValue, setOpenValue] = useState<string | null>(defaultValue ?? null);
  const value = useMemo(
    () => ({
      openValue,
      toggle: (itemValue: string) => {
        setOpenValue((current) => (current === itemValue ? null : itemValue));
      }
    }),
    [openValue]
  );

  return (
    <AccordionContext.Provider value={value}>
      <div className={cn("ui-accordion", className)} {...props}>
        {children}
      </div>
    </AccordionContext.Provider>
  );
}

type AccordionItemProps = HTMLAttributes<HTMLDivElement> & {
  value: string;
};

export const AccordionItem = forwardRef<HTMLDivElement, AccordionItemProps>(
  ({ className, value, ...props }, ref) => (
    <AccordionItemContext.Provider value={value}>
      <div ref={ref} className={cn("ui-accordion-item", className)} {...props} />
    </AccordionItemContext.Provider>
  )
);

AccordionItem.displayName = "AccordionItem";

export const AccordionTrigger = forwardRef<HTMLButtonElement, ButtonHTMLAttributes<HTMLButtonElement>>(
  ({ className, children, ...props }, ref) => {
    const accordion = useContext(AccordionContext);
    const itemValue = useContext(AccordionItemContext);
    const open = Boolean(accordion && itemValue && accordion.openValue === itemValue);
    const contentId = itemValue ? `accordion-content-${itemValue}` : undefined;

    return (
      <button
        ref={ref}
        type="button"
        className={cn("ui-accordion-trigger", className)}
        aria-expanded={open}
        aria-controls={contentId}
        onClick={(event) => {
          props.onClick?.(event);
          if (!event.defaultPrevented && accordion && itemValue) {
            accordion.toggle(itemValue);
          }
        }}
        {...props}
      >
        <span>{children}</span>
        <ChevronDown className={cn("ui-accordion-icon", open && "ui-accordion-icon-open")} aria-hidden="true" />
      </button>
    );
  }
);

AccordionTrigger.displayName = "AccordionTrigger";

export const AccordionContent = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => {
    const accordion = useContext(AccordionContext);
    const itemValue = useContext(AccordionItemContext);
    const open = Boolean(accordion && itemValue && accordion.openValue === itemValue);

    if (!open) {
      return null;
    }

    return (
      <div
        ref={ref}
        id={itemValue ? `accordion-content-${itemValue}` : undefined}
        className={cn("ui-accordion-content", className)}
        {...props}
      />
    );
  }
);

AccordionContent.displayName = "AccordionContent";
