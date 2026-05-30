"use client";
import { Card, CardBody, Progress } from "@heroui/react";
import { Targets } from "@/lib/types";

interface TotalMacros {
  calories: number;
  protein: number;
  fat: number;
  carbs: number;
}

interface Props {
  targets: Targets;
  achieved: TotalMacros;
}

function MacroCard({
  emoji,
  label,
  target,
  achieved,
  unit,
  color,
  bg,
}: {
  emoji: string;
  label: string;
  target: number;
  achieved: number;
  unit: string;
  color: "warning" | "success" | "danger" | "primary";
  bg: string;
}) {
  const pct      = target > 0 ? Math.min(110, Math.round((achieved / target) * 100)) : 0;
  const onTarget = pct >= 90 && pct <= 110;

  return (
    <Card shadow="none" className={`border ${bg}`}>
      <CardBody className="p-5 gap-3">
        <div className="flex items-start justify-between">
          <span className="text-3xl">{emoji}</span>
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
            onTarget ? "bg-green-100 text-green-700" : "bg-gray-100 text-gray-500"
          }`}>
            {pct}%
          </span>
        </div>

        <div>
          <p className="text-xs text-gray-500 font-semibold uppercase tracking-wide mb-1">
            {label}
          </p>
          {/* Target = the goal; shown as primary */}
          <p className="text-2xl font-bold text-gray-900">
            {target}
            <span className="text-sm font-normal text-gray-400 ml-1">{unit}</span>
          </p>
          <p className="text-xs text-gray-400 mt-0.5">Goal (Mifflin-St Jeor)</p>
        </div>

        {/* Planned = what the meal plan provides */}
        <div className="pt-1 border-t border-gray-100">
          <p className="text-xs text-gray-500 mb-1.5">
            Planned:{" "}
            <span className={`font-semibold ${onTarget ? "text-green-600" : "text-gray-700"}`}>
              {achieved}{unit}
            </span>
          </p>
          <Progress
            size="sm"
            value={pct}
            color={color}
            aria-label={label}
            classNames={{ track: "bg-white" }}
          />
        </div>
      </CardBody>
    </Card>
  );
}

export default function MacroSummary({ targets, achieved }: Props) {
  return (
    <section>
      <h2 className="text-lg font-bold text-gray-800 mb-1">Daily Targets vs Planned</h2>
      <p className="text-xs text-gray-400 mb-3">
        Goal = your calculated daily requirement. Planned = what the meal plan provides.
      </p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <MacroCard
          emoji="🔥" label="Calories"
          target={targets.daily_calories} achieved={achieved.calories}
          unit=" kcal" color="warning" bg="border-orange-100 bg-orange-50/40"
        />
        <MacroCard
          emoji="💪" label="Protein"
          target={targets.macros.protein_g} achieved={achieved.protein}
          unit="g" color="primary" bg="border-blue-100 bg-blue-50/40"
        />
        <MacroCard
          emoji="🥑" label="Fat"
          target={targets.macros.fat_g} achieved={achieved.fat}
          unit="g" color="danger" bg="border-red-100 bg-red-50/40"
        />
        <MacroCard
          emoji="🌾" label="Carbs"
          target={targets.macros.carbs_g} achieved={achieved.carbs}
          unit="g" color="success" bg="border-green-100 bg-green-50/40"
        />
      </div>
    </section>
  );
}
