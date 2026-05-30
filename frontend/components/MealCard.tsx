"use client";
import { Card, CardHeader, CardBody, Chip, Divider } from "@heroui/react";
import { MealData } from "@/lib/types";

const MEAL_META: Record<string, { emoji: string; accent: string; badge: string }> = {
  breakfast: { emoji: "🌅", accent: "bg-amber-50  border-amber-100",  badge: "warning"  },
  lunch:     { emoji: "☀️", accent: "bg-sky-50    border-sky-100",    badge: "primary"  },
  dinner:    { emoji: "🌙", accent: "bg-indigo-50 border-indigo-100", badge: "secondary" },
  snack:     { emoji: "🍎", accent: "bg-green-50  border-green-100",  badge: "success"  },
};

interface Props {
  name: string;
  data: MealData;
}

export default function MealCard({ name, data }: Props) {
  const meta = MEAL_META[name] ?? { emoji: "🍽️", accent: "bg-gray-50 border-gray-100", badge: "default" };
  const m    = data.macros;

  return (
    <Card shadow="none" className={`border ${meta.accent}`}>
      {/* Header */}
      <CardHeader className="px-5 pt-5 pb-3 flex-col items-start gap-2">
        <div className="flex w-full items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="text-xl">{meta.emoji}</span>
            <span className="font-bold text-gray-900 capitalize">{name}</span>
          </div>
          <Chip size="sm" variant="flat" color={meta.badge as never}>
            {m.calories} kcal
          </Chip>
        </div>
        <div className="flex gap-4 text-xs text-gray-500">
          <span>
            P <strong className="text-gray-700">{m.protein}g</strong>
          </span>
          <span>
            F <strong className="text-gray-700">{m.fat}g</strong>
          </span>
          <span>
            C <strong className="text-gray-700">{m.carbs}g</strong>
          </span>
        </div>
      </CardHeader>

      <Divider />

      {/* Food items */}
      <CardBody className="px-5 py-4 gap-3">
        {data.items.map((item, i) => (
          <div key={i} className="flex flex-col gap-0.5">
            <div className="flex items-start gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-gray-300 shrink-0 mt-1.5" />
              <span className="text-sm font-medium text-gray-800 capitalize leading-snug">
                {item.food_name}
              </span>
            </div>
            <div className="flex items-center gap-2 text-xs text-gray-400 pl-3.5">
              <span className="font-semibold text-gray-500">{item.grams}g</span>
              <span>·</span>
              <span>{item.calories} kcal</span>
              <span>·</span>
              <span>P {item.protein}g</span>
            </div>
          </div>
        ))}
      </CardBody>
    </Card>
  );
}
