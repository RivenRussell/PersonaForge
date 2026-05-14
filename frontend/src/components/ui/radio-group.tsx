import { forwardRef, type HTMLAttributes, type InputHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

export const RadioGroup = forwardRef<HTMLDivElement, HTMLAttributes<HTMLDivElement>>(
  ({ className, ...props }, ref) => (
    <div ref={ref} role="radiogroup" className={cn("ui-radio-group", className)} {...props} />
  )
);

RadioGroup.displayName = "RadioGroup";

export const RadioGroupItem = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input ref={ref} type="radio" className={cn("ui-radio-item", className)} {...props} />
  )
);

RadioGroupItem.displayName = "RadioGroupItem";
