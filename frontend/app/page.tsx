"use client";
import { useState } from "react";
import { Divider } from "@heroui/react";
import AppNavbar    from "@/components/Navbar";
import ProfileTabs  from "@/components/ProfileTabs";
import MacroSummary from "@/components/MacroSummary";
import MealPlan     from "@/components/MealPlan";
import FoodSwap     from "@/components/FoodSwap";
import { PlanResponse } from "@/lib/types";

export default function Home() {
  const [result, setResult] = useState<PlanResponse | null>(null);

  return (
    <div className="min-h-screen">
      <AppNavbar />

      <main className="max-w-4xl mx-auto px-4 py-10 space-y-10">

        {/* ── Hero ──────────────────────────────────────────────────────── */}
        <div className="text-center space-y-4">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-green-100 text-green-700 text-xs font-semibold tracking-wide">
            🥗 NutriPlan
          </span>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-gray-900 leading-tight">
            Your Personalized<br />
            <span className="text-green-600">Nutrition Plan</span>
          </h1>
          <p className="text-gray-400 text-base max-w-lg mx-auto">
            Describe yourself and get an AI-generated daily meal plan with accurate macros,
            grounded in real food data — not guesses.
          </p>
        </div>

        {/* ── Input ─────────────────────────────────────────────────────── */}
        <ProfileTabs onResult={setResult} />

        {/* ── Results ───────────────────────────────────────────────────── */}
        {result && (
          <div id="results" className="space-y-8 pt-2">
            <Divider />

            {/* Explanation banner */}
            {result.explanation && (
              <div className="flex gap-3 p-4 bg-green-50 border border-green-100 rounded-2xl">
                <span className="text-green-500 text-lg shrink-0">💡</span>
                <p className="text-green-800 text-sm leading-relaxed">
                  {result.explanation}
                </p>
              </div>
            )}

            {/* Macro summary */}
            <MacroSummary
              targets={result.targets}
              achieved={result.plan.total_macros}
            />

            {/* Meal cards */}
            <MealPlan plan={result.plan} />

            {/* Food swap */}
            <FoodSwap
              plan={result.plan}
              targets={result.targets}
              profile={result.profile}
              onUpdate={(updated) => setResult({ ...result, plan: updated })}
            />
          </div>
        )}
      </main>
    </div>
  );
}
