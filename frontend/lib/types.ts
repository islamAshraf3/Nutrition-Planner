export interface MacroTargets {
  protein_g: number;
  fat_g: number;
  carbs_g: number;
}

export interface Targets {
  bmr: number;
  tdee: number;
  daily_calories: number;
  macros: MacroTargets;
}

export interface FoodItem {
  food_name: string;
  grams: number;
  calories: number;
  protein: number;
  fat: number;
  carbs: number;
}

export interface MealData {
  items: FoodItem[];
  macros: {
    calories: number;
    protein: number;
    fat: number;
    carbs: number;
  };
}

export interface Plan {
  meals: Record<string, MealData>;
  total_macros: {
    calories: number;
    protein: number;
    fat: number;
    carbs: number;
  };
}

export interface Profile {
  age: number;
  sex: string;
  height_cm: number;
  weight_kg: number;
  activity_level: string;
  goal: string;
  diet_type: string;
  medical_conditions: string[];
}

export interface PlanResponse {
  profile: Profile;
  targets: Targets;
  plan: Plan;
  explanation: string;
  inbody_data?: Record<string, number | null>;
}
