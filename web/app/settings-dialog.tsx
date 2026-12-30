"use client";

import type { Ref } from "react";
import { accentColors, accents, backgrounds, defaultSettings, sizes, themes, type Settings } from "./settings";

type Props = {
  ref: Ref<HTMLDialogElement>;
  settings: Settings;
  onChange: (changes: Partial<Settings>) => void;
};

const capitalize = (word: string) => word[0].toUpperCase() + word.slice(1);

function Choices<T extends string>(props: {
  label: string;
  name: string;
  options: readonly T[];
  value: T;
  onSelect: (value: T) => void;
  colors?: Record<T, string>;
}) {
  return (
    <fieldset>
      <legend className="mb-2 font-medium">{props.label}</legend>
      <div className="flex flex-wrap gap-2">
        {props.options.map((option) => (
          <label
            key={option}
            className="flex cursor-pointer items-center gap-2 rounded-full border border-line px-3.5 py-1.5 has-checked:border-accent-text has-checked:bg-panel has-checked:font-medium has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent-text"
          >
            <input
              type="radio"
              name={props.name}
              checked={props.value === option}
              onChange={() => props.onSelect(option)}
              className="sr-only"
            />
            {props.colors && (
              <span className="size-4 rounded-full" style={{ background: props.colors[option] }} aria-hidden />
            )}
            {capitalize(option)}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function SettingsDialog({ ref, settings, onChange }: Props) {
  return (
    <dialog
      ref={ref}
      aria-labelledby="settings-title"
      className="m-auto w-[min(28rem,calc(100vw-2rem))] glass glass-solid fixed! rounded-3xl p-6 text-foreground backdrop:bg-black/40 backdrop:backdrop-blur-sm"
    >
      <form method="dialog" className="flex flex-col gap-5">
        <h2 id="settings-title" className="text-xl font-semibold">
          Customize
        </h2>

        <label className="flex flex-col gap-2 font-medium">
          Assistant name
          <input
            value={settings.name}
            onChange={(event) => onChange({ name: event.target.value })}
            maxLength={30}
            placeholder={defaultSettings.name}
            className="rounded-xl border border-line bg-transparent px-3 py-2 font-normal"
          />
        </label>

        <label className="flex flex-col gap-2 font-medium">
          Your area
          <input
            value={settings.area}
            onChange={(event) => onChange({ area: event.target.value })}
            maxLength={100}
            placeholder="Baner, Pune"
            aria-describedby="area-help"
            className="rounded-xl border border-line bg-transparent px-3 py-2 font-normal"
          />
          <span id="area-help" className="text-sm font-normal text-muted">
            Used for questions like &quot;ATM near me&quot;. It is sent to Groq with your questions.
          </span>
        </label>

        <Choices
          label="Theme"
          name="theme"
          options={themes}
          value={settings.theme}
          onSelect={(theme) => onChange({ theme })}
        />
        <Choices
          label="Color"
          name="accent"
          options={accents}
          value={settings.accent}
          onSelect={(accent) => onChange({ accent })}
          colors={accentColors}
        />
        <Choices
          label="Text size"
          name="size"
          options={sizes}
          value={settings.size}
          onSelect={(size) => onChange({ size })}
        />
        <Choices
          label="Background dots"
          name="background"
          options={backgrounds}
          value={settings.background}
          onSelect={(background) => onChange({ background })}
        />

        <div className="flex justify-between">
          <button type="button" onClick={() => onChange({ ...defaultSettings, sidebar: settings.sidebar })} className="rounded-md px-2 py-2 text-muted hover:text-foreground">
            Reset to default
          </button>
          <button className="glass-accent rounded-full px-5 py-2 font-medium text-white">Done</button>
        </div>
      </form>
    </dialog>
  );
}
