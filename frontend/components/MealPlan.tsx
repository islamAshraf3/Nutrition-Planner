"use client";
import { Plan } from "@/lib/types";
import MealCard from "./MealCard";

const ORDER = ["breakfast", "lunch", "dinner", "snack"];

export default function MealPlan({ plan }: { plan: Plan }) {
  return (
    <section>
      <h2 className="text-lg font-bold text-gray-800 mb-3">Meal Plan</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {ORDER.map(
          (meal) =>
            plan.meals[meal] && (
              <MealCard key={meal} name={meal} data={plan.meals[meal]} />
            )
        )}
      </div>
    </section>
  );
}
