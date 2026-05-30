"use client";
import { useState } from "react";
import { Tabs, Tab, Card, CardBody, Button, Textarea, Input } from "@heroui/react";
import { generateFromText, generateFromForm, generateFromInBody } from "@/lib/api";
import { PlanResponse } from "@/lib/types";

const DEFAULT_MODEL = "M1 - Consistent";

interface Props {
  onResult: (r: PlanResponse) => void;
}

function NativeSelect({
  label, value, onChange, children,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <label className="text-xs font-medium text-gray-500 pl-1">{label}</label>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full h-11 px-3 bg-white border-2 border-gray-200 rounded-xl text-sm text-gray-800 focus:outline-none focus:border-green-500 hover:border-gray-300 transition-colors cursor-pointer"
      >
        {children}
      </select>
    </div>
  );
}

export default function ProfileTabs({ onResult }: Props) {
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState("");

  // Text tab
  const [text, setText] = useState("");

  // Manual form — plain strings instead of Sets
  const [age,      setAge]      = useState("25");
  const [sex,      setSex]      = useState("male");
  const [weight,   setWeight]   = useState("70");
  const [height,   setHeight]   = useState("175");
  const [activity, setActivity] = useState("moderate");
  const [goal,     setGoal]     = useState("maintenance");
  const [diet,     setDiet]     = useState("balanced");

  // InBody tab
  const [inbodyFile,     setInbodyFile]     = useState<File | null>(null);
  const [inbodyAge,      setInbodyAge]      = useState("25");
  const [inbodySex,      setInbodySex]      = useState("male");
  const [inbodyActivity, setInbodyActivity] = useState("moderate");
  const [inbodyGoal,     setInbodyGoal]     = useState("muscle_gain");

  const run = async (fn: () => Promise<PlanResponse>) => {
    setLoading(true);
    setError("");
    try {
      const data = await fn();
      onResult(data);
      setTimeout(() => {
        document.getElementById("results")?.scrollIntoView({ behavior: "smooth" });
      }, 100);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  };

  const inputWrap = "bg-white border-2 border-gray-200 hover:border-gray-300";

  return (
    <div className="space-y-4">
      <Tabs
        aria-label="Input method"
        variant="bordered"
        color="success"
        size="lg"
        classNames={{
          tabList:    "gap-2 border border-gray-200 rounded-xl p-1 bg-gray-50",
          tab:        "rounded-lg font-medium data-[selected=true]:bg-white data-[selected=true]:shadow-sm",
          cursor:     "hidden",
          tabContent: "group-data-[selected=true]:text-green-700",
        }}
      >
        {/* ── Tab 1: Natural language ─────────────────────────────────── */}
        <Tab key="text" title="✍️  Describe Yourself">
          <Card shadow="none" className="border-2 border-gray-200 bg-white rounded-xl mt-2">
            <CardBody className="p-6 gap-4">
              <p className="text-sm text-gray-500">
                Write naturally — age, weight, height, activity level, and goal. Supports lbs and ft/in.
              </p>
              <Textarea
                placeholder="e.g. I'm a 25 year old male, 180 lbs, 5'11, gym 5x a week, want to build muscle"
                minRows={3}
                value={text}
                onValueChange={setText}
                classNames={{ inputWrapper: inputWrap }}
              />
              <Button
                color="success" variant="bordered" size="lg" isLoading={loading}
                onPress={() => run(() => generateFromText(text, DEFAULT_MODEL))}
                className="w-full font-semibold border-2"
              >
                {loading ? "Generating plan…" : "Generate My Meal Plan"}
              </Button>
            </CardBody>
          </Card>
        </Tab>

        {/* ── Tab 2: Manual form ──────────────────────────────────────── */}
        <Tab key="form" title="📋  Manual Entry">
          <Card shadow="none" className="border-2 border-gray-200 bg-white rounded-xl mt-2">
            <CardBody className="p-6 gap-4">
              <div className="grid grid-cols-2 gap-4">
                <Input
                  label="Age" type="number" value={age} onValueChange={setAge}
                  classNames={{ inputWrapper: inputWrap }}
                />
                <NativeSelect label="Sex" value={sex} onChange={setSex}>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                </NativeSelect>
                <Input
                  label="Weight (kg)" type="number" value={weight} onValueChange={setWeight}
                  classNames={{ inputWrapper: inputWrap }}
                />
                <Input
                  label="Height (cm)" type="number" value={height} onValueChange={setHeight}
                  classNames={{ inputWrapper: inputWrap }}
                />
                <NativeSelect label="Activity Level" value={activity} onChange={setActivity}>
                  <option value="sedentary">Sedentary</option>
                  <option value="light">Light</option>
                  <option value="moderate">Moderate</option>
                  <option value="active">Active</option>
                </NativeSelect>
                <NativeSelect label="Goal" value={goal} onChange={setGoal}>
                  <option value="weight_loss">Weight Loss</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="muscle_gain">Muscle Gain</option>
                </NativeSelect>
              </div>
              <NativeSelect label="Diet Type" value={diet} onChange={setDiet}>
                <option value="balanced">Balanced</option>
                <option value="vegetarian">Vegetarian</option>
                <option value="vegan">Vegan</option>
                <option value="keto">Keto</option>
                <option value="low_carb">Low Carb</option>
              </NativeSelect>
              <Button
                color="success" variant="bordered" size="lg" isLoading={loading}
                onPress={() =>
                  run(() =>
                    generateFromForm(
                      { age: +age, sex, weight_kg: +weight, height_cm: +height,
                        activity_level: activity, goal, diet_type: diet },
                      DEFAULT_MODEL
                    )
                  )
                }
                className="w-full font-semibold border-2"
              >
                {loading ? "Generating plan…" : "Generate My Meal Plan"}
              </Button>
            </CardBody>
          </Card>
        </Tab>

        {/* ── Tab 3: InBody scan ──────────────────────────────────────── */}
        <Tab key="inbody" title="📷  InBody Scan">
          <Card shadow="none" className="border-2 border-gray-200 bg-white rounded-xl mt-2">
            <CardBody className="p-6 gap-4">
              <p className="text-sm text-gray-500">
                Upload your InBody report — weight and body composition are read automatically.
              </p>
              <div
                className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center cursor-pointer hover:border-green-400 hover:bg-green-50/40 transition-all"
                onClick={() => document.getElementById("inbody-file")?.click()}
              >
                <input
                  id="inbody-file" type="file" accept="image/*" className="hidden"
                  onChange={(e) => setInbodyFile(e.target.files?.[0] ?? null)}
                />
                {inbodyFile ? (
                  <p className="text-green-600 font-medium">✅ {inbodyFile.name}</p>
                ) : (
                  <>
                    <p className="text-4xl mb-2">📷</p>
                    <p className="text-gray-400 text-sm">Click to upload InBody scan (JPG or PNG)</p>
                  </>
                )}
              </div>
              <div className="grid grid-cols-2 gap-4">
                <Input
                  label="Age" type="number" value={inbodyAge} onValueChange={setInbodyAge}
                  classNames={{ inputWrapper: inputWrap }}
                />
                <NativeSelect label="Sex" value={inbodySex} onChange={setInbodySex}>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                </NativeSelect>
                <NativeSelect label="Activity Level" value={inbodyActivity} onChange={setInbodyActivity}>
                  <option value="sedentary">Sedentary</option>
                  <option value="light">Light</option>
                  <option value="moderate">Moderate</option>
                  <option value="active">Active</option>
                </NativeSelect>
                <NativeSelect label="Goal" value={inbodyGoal} onChange={setInbodyGoal}>
                  <option value="weight_loss">Weight Loss</option>
                  <option value="maintenance">Maintenance</option>
                  <option value="muscle_gain">Muscle Gain</option>
                </NativeSelect>
              </div>
              <Button
                color="success" variant="bordered" size="lg" isLoading={loading}
                isDisabled={!inbodyFile}
                onPress={() => {
                  if (!inbodyFile) return;
                  const fd = new FormData();
                  fd.append("file", inbodyFile);
                  fd.append("age", inbodyAge);
                  fd.append("sex", inbodySex);
                  fd.append("activity_level", inbodyActivity);
                  fd.append("goal", inbodyGoal);
                  fd.append("model", DEFAULT_MODEL);
                  run(() => generateFromInBody(fd));
                }}
                className="w-full font-semibold border-2"
              >
                {loading ? "Extracting & generating…" : "Extract & Generate Plan"}
              </Button>
            </CardBody>
          </Card>
        </Tab>
      </Tabs>

      {error && (
        <div className="p-4 bg-red-50 border-2 border-red-200 rounded-xl text-red-600 text-sm">
          ❌ {error}
        </div>
      )}
    </div>
  );
}
