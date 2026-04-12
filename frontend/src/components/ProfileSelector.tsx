"use client";

import type { MarketProfile } from "@/lib/types";

const PROFILE_FLAGS: Record<string, string> = {
  uk: "🇬🇧",
  "dach-traditional": "🇩🇪",
  "dach-international": "🇩🇪",
  france: "🇫🇷",
  netherlands: "🇳🇱",
  nordics: "🇸🇪",
  "southern-europe": "🇪🇺",
  cee: "🇵🇱",
  europass: "🇪🇺"
};

interface ProfileSelectorProps {
  profiles: MarketProfile[];
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

export function ProfileSelector({
  profiles,
  value,
  onChange,
  disabled = false
}: ProfileSelectorProps) {
  return (
    <label className="block space-y-2">
      <span className="text-sm font-semibold text-slate-900">Market profile</span>
      <select
        className="w-full rounded-2xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 shadow-sm transition hover:border-slate-400 disabled:cursor-not-allowed disabled:bg-slate-100"
        disabled={disabled}
        onChange={(event) => {
          onChange(event.target.value);
        }}
        value={value}
      >
        {profiles.map((profile) => {
          const flag = PROFILE_FLAGS[profile.profile_id] ?? "🇪🇺";
          return (
            <option key={profile.profile_id} value={profile.profile_id}>
              {`${profile.name} ${flag}`}
            </option>
          );
        })}
      </select>
      <p className="text-xs leading-5 text-slate-500">
        Defaults to the UK profile and adjusts scoring guidance to local CV conventions.
      </p>
    </label>
  );
}