import type { ReactNode } from "react";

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
}

export default function JellyRadio<T extends string>({
  name,
  label,
  value,
  options,
  onChange,
  className = "",
  renderPrefix,
}: JellyRadioProps<T>) {
  return (
    <fieldset className={`jelly-radio ${className}`}>
      <legend>{label}</legend>
      <div className="jelly-radio__options">
        {options.map((option) => (
          <label
            className={`jelly-radio__option${value === option.value ? " is-selected" : ""}`}
            key={option.value}
          >
            <input
              checked={value === option.value}
              name={name}
              onChange={() => onChange(option.value)}
              type="radio"
              value={option.value}
            />
            {renderPrefix?.(option.value)}
            <span>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}
