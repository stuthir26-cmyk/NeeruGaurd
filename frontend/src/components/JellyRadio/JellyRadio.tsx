import type { CSSProperties, ReactNode } from "react";

export interface RadioOption<T extends string> {
  value: T;
  label: string;
}

interface JellyRadioProps<T extends string> {
  name: string;
  label: string;
  value: T;
  options: RadioOption<T>[];
  onChange: (value: T) => void;
  className?: string;
  renderPrefix?: (value: T) => ReactNode;
  size?: "sm" | "md" | "lg";
  /** Hide the legend visually (it stays available to screen readers). */
  hideLabel?: boolean;
}

export default function JellyRadio<T extends string>({
  name,
  label,
  value,
  options,
  onChange,
  className = "",
  renderPrefix,
  size = "md",
  hideLabel = false,
}: JellyRadioProps<T>) {
  return (
    <fieldset className={`jelly-radio jelly-radio--${size} ${className}`}>
      <legend className={hideLabel ? "sr-only" : undefined}>{label}</legend>
      <div className="jelly-radio__options">
        {options.map((option, index) => (
          <label
            className={`jelly-radio__option${value === option.value ? " is-selected" : ""}`}
            key={option.value}
            style={{ "--jelly-index": index } as CSSProperties}
          >
            <input
              checked={value === option.value}
              name={name}
              onChange={() => onChange(option.value)}
              type="radio"
              value={option.value}
            />
            {renderPrefix?.(option.value)}
            <span className="jelly-radio__label">{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
