// src/components/WelcomeBanner.jsx – shared post-login hero (profile + SparkBadge)
import React from "react";
import { LogOut } from "lucide-react";
import { SparkBadge } from "./threeui/SparkBadge";

const initialsOf = (name = "") =>
  name.trim().split(/\s+/).slice(0, 2).map((w) => w[0]?.toUpperCase() || "").join("") || "NC";

export default function WelcomeBanner({
  name, role, subtitle,
  details = [],      // [{ label, value }]
  tags = [],         // ["Faculty Member", ...]
  active = true,
  onLogout,
  children,          // action buttons
}) {
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  const shown = details.filter((d) => d.value !== undefined && d.value !== null && d.value !== "");

  return (
    <section className="nc-banner relative overflow-hidden rounded-3xl border border-white/15 bg-black/75 text-white backdrop-blur-2xl shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]">
      <div className="grid items-stretch lg:grid-cols-[1.25fr_1fr]">
        <div className="relative z-10 flex flex-col gap-5 sm:gap-6 p-4 sm:p-8">
          <div className="flex items-center gap-3 sm:gap-4">
            <div className="relative shrink-0">
              <div className="flex size-14 items-center justify-center rounded-2xl bg-white text-xl font-bold text-black sm:size-20 sm:text-3xl">
                {initialsOf(name)}
              </div>
              {active && (
                <span className="absolute -bottom-1 -right-1 size-4 rounded-full border-2 border-black bg-emerald-400" title="Active" />
              )}
            </div>
            <div className="min-w-0 flex-1">
              <span className="text-[11px] sm:text-xs font-medium uppercase tracking-widest text-white/50">
                NeuroCampus · {role}
              </span>
              <h1 className="break-words text-xl font-extrabold leading-tight tracking-tight sm:text-3xl">
                {greet}{name ? `, ${name}` : ""}
              </h1>
              {subtitle && <p className="mt-0.5 break-words text-xs sm:text-sm text-white/55">{subtitle}</p>}
            </div>
          </div>

          {shown.length > 0 && (
            <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {shown.map((d) => (
                <div key={d.label} className={`rounded-2xl bg-white/[0.06] px-4 py-3 ring-1 ring-white/10 ${d.wide ? "sm:col-span-2" : ""}`}>
                  <dt className="text-xs text-white/45">{d.label}</dt>
                  <dd className="break-all sm:truncate font-semibold">{d.value}</dd>
                </div>
              ))}
            </dl>
          )}

          <div className="flex flex-wrap items-center gap-2">
            {tags.map((t) => (
              <span key={t} className="rounded-full border border-white/15 px-3 py-1 text-xs font-medium text-white/70">{t}</span>
            ))}
            {active && (
              <span className="rounded-full bg-emerald-400/15 px-3 py-1 text-xs font-semibold text-emerald-300">Active</span>
            )}
          </div>

          {(children || onLogout) && (
            <div className="flex flex-wrap gap-3">
              {children}
              {onLogout && (
                <button onClick={onLogout}
                  className="inline-flex h-11 items-center gap-2 rounded-2xl px-4 text-sm font-semibold text-white/60 transition hover:bg-red-500/10 hover:text-red-300 active:scale-95">
                  <LogOut className="size-4" /> Logout
                </button>
              )}
            </div>
          )}
        </div>

        {/* fixed height so the SVVV badge always has room to render */}
        <div className="relative h-60 min-h-[240px] sm:h-80 sm:min-h-[320px] lg:h-auto lg:min-h-[340px]">
          <div className="shader-frame absolute inset-0">
            <SparkBadge speed={1.0} particleAmount={1.0} rainAmount={1.0} turbulence={1.0} spread={1.0} />
          </div>
        </div>
      </div>
    </section>
  );
}
