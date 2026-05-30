"use client";
import { useState } from "react";
import { Card, CardBody, Input, Button, Chip } from "@heroui/react";
import { swapFoods } from "@/lib/api";
import { Plan, Profile, Targets } from "@/lib/types";

interface Props {
  plan:     Plan;
  targets:  Targets;
  profile:  Profile;
  onUpdate: (plan: Plan) => void;
}

export default function FoodSwap({ plan, targets, profile, onUpdate }: Props) {
  const [feedback, setFeedback] = useState("");
  const [loading,  setLoading]  = useState(false);
  const [changes,  setChanges]  = useState<string[]>([]);
  const [error,    setError]    = useState("");

  const handleSwap = async () => {
    if (!feedback.trim()) return;
    setLoading(true);
    setError("");
    try {
      const { plan: updated, changes: swaps } = await swapFoods(
        plan, targets, profile, feedback
      );
      onUpdate(updated);
      setChanges(swaps);
      setFeedback("");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to swap");
    } finally {
      setLoading(false);
    }
  };

  return (
    <section>
      <h2 className="text-lg font-bold text-gray-800 mb-3">Swap Foods</h2>
      <Card shadow="none" className="border border-gray-100 bg-white">
        <CardBody className="p-5 gap-4">
          <p className="text-sm text-gray-500">
            Tell us what you want to avoid — we&apos;ll find a nutritionally equivalent replacement using semantic search.
          </p>

          <div className="flex gap-3">
            <Input
              placeholder='e.g. "no eggs", "I hate salmon", "remove broccoli"'
              value={feedback}
              onValueChange={setFeedback}
              onKeyDown={(e) => e.key === "Enter" && handleSwap()}
              classNames={{ inputWrapper: "bg-gray-50 border border-gray-200" }}
            />
            <Button
              color="success"
              isLoading={loading}
              onPress={handleSwap}
              className="font-semibold shrink-0"
            >
              Apply
            </Button>
          </div>

          {error && (
            <p className="text-red-500 text-sm">❌ {error}</p>
          )}

          {changes.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">
                Substitutions applied
              </p>
              <div className="flex flex-wrap gap-2">
                {changes.map((c, i) => (
                  <Chip key={i} color="success" variant="flat" size="sm">
                    {c.replace(/\*\*/g, "")}
                  </Chip>
                ))}
              </div>
            </div>
          )}
        </CardBody>
      </Card>
    </section>
  );
}
