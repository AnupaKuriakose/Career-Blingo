import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, Calendar, CheckCircle2, Code2, Plus, Trash2 } from "lucide-react";
import { api } from "../lib/api";

export function InterviewPrepWorkspace() {
  const queryClient = useQueryClient();
  const [subTab, setSubTab] = useState<"rounds" | "coding" | "stories">("rounds");
  const [selectedRoundId, setSelectedRoundId] = useState<number | null>(null);
  const [dueOnly, setDueOnly] = useState(false);

  // --- Forms state ---
  const [roundForm, setRoundForm] = useState({
    company_name: "",
    round_name: "",
    round_type: "mixed" as "coding" | "system_design" | "behavioral" | "mixed",
    scheduled_at: "",
  });

  const [probForm, setProbForm] = useState({
    title: "",
    platform: "LeetCode",
    pattern: "Sliding Window",
    difficulty: "Medium" as "Easy" | "Medium" | "Hard",
    complexity_notes: "",
    solution_notes: "",
    mistakes_log: "",
    confidence: 3,
  });

  const [storyForm, setStoryForm] = useState({
    title: "",
    competency: "Ownership",
    situation: "",
    task: "",
    action: "",
    result: "",
    confidence: 3,
  });

  // --- Queries ---
  const roundsQuery = useQuery({ queryKey: ["prep-rounds"], queryFn: () => api.getRounds() });
  const problemsQuery = useQuery({
    queryKey: ["prep-problems", dueOnly],
    queryFn: () => api.getProblems(dueOnly),
  });
  const storiesQuery = useQuery({ queryKey: ["prep-stories"], queryFn: () => api.getStories() });
  const scheduleQuery = useQuery({
    queryKey: ["prep-schedule", selectedRoundId],
    queryFn: () => api.getRoundSchedule(selectedRoundId!),
    enabled: selectedRoundId !== null,
  });

  // --- Mutations ---
  const createRound = useMutation({
    mutationFn: () =>
      api.createRound({
        ...roundForm,
        scheduled_at: new Date(roundForm.scheduled_at).toISOString(),
      }),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ["prep-rounds"] });
      setRoundForm({ company_name: "", round_name: "", round_type: "mixed", scheduled_at: "" });
      setSelectedRoundId(created.id);
    },
  });

  const createProblem = useMutation({
    mutationFn: () => api.createProblem(probForm),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prep-problems"] });
      setProbForm({
        title: "",
        platform: "LeetCode",
        pattern: "Sliding Window",
        difficulty: "Medium",
        complexity_notes: "",
        solution_notes: "",
        mistakes_log: "",
        confidence: 3,
      });
    },
  });

  const reviewProblem = useMutation({
    mutationFn: ({ id, quality }: { id: number; quality: number }) => api.reviewProblem(id, quality),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prep-problems"] });
      if (selectedRoundId) queryClient.invalidateQueries({ queryKey: ["prep-schedule", selectedRoundId] });
    },
  });

  const createStory = useMutation({
    mutationFn: () => api.createStory({ ...storyForm, tags: [] }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prep-stories"] });
      setStoryForm({
        title: "",
        competency: "Ownership",
        situation: "",
        task: "",
        action: "",
        result: "",
        confidence: 3,
      });
    },
  });

  const markPracticed = useMutation({
    mutationFn: (id: number) => api.markStoryPracticed(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["prep-stories"] }),
  });

  const deleteRound = useMutation({
    mutationFn: (id: number) => api.deleteRound(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prep-rounds"] });
      setSelectedRoundId(null);
    },
  });

  const deleteProblem = useMutation({
    mutationFn: (id: number) => api.deleteProblem(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["prep-problems"] }),
  });

  const deleteStory = useMutation({
    mutationFn: (id: number) => api.deleteStory(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["prep-stories"] }),
  });

  return (
    <div className="space-y-6">
      {/* Sub-navigation */}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setSubTab("rounds")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
            subTab === "rounds" ? "bg-indigo-600 text-white" : "border border-slate-800 bg-slate-900 text-slate-300 hover:text-white"
          }`}
        >
          <Calendar className="h-4 w-4" /> Countdown & Rounds
        </button>
        <button
          type="button"
          onClick={() => setSubTab("coding")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
            subTab === "coding" ? "bg-indigo-600 text-white" : "border border-slate-800 bg-slate-900 text-slate-300 hover:text-white"
          }`}
        >
          <Code2 className="h-4 w-4" /> Coding Bank (SM-2)
        </button>
        <button
          type="button"
          onClick={() => setSubTab("stories")}
          className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
            subTab === "stories" ? "bg-indigo-600 text-white" : "border border-slate-800 bg-slate-900 text-slate-300 hover:text-white"
          }`}
        >
          <BookOpen className="h-4 w-4" /> STAR Story Bank
        </button>
      </div>

      {/* 1. Countdown Rounds & Schedule */}
      {subTab === "rounds" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3">
              <h3 className="text-sm font-semibold text-white">Add Upcoming Interview Round</h3>
              <input
                type="text"
                placeholder="Company (e.g. Stripe)"
                value={roundForm.company_name}
                onChange={(e) => setRoundForm({ ...roundForm, company_name: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
              <input
                type="text"
                placeholder="Round Name (e.g. Technical Screen)"
                value={roundForm.round_name}
                onChange={(e) => setRoundForm({ ...roundForm, round_name: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
              />
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={roundForm.round_type}
                  onChange={(e) => setRoundForm({ ...roundForm, round_type: e.target.value as any })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
                >
                  <option value="mixed">Mixed</option>
                  <option value="coding">Coding</option>
                  <option value="system_design">System Design</option>
                  <option value="behavioral">Behavioral</option>
                </select>
                <input
                  type="datetime-local"
                  value={roundForm.scheduled_at}
                  onChange={(e) => setRoundForm({ ...roundForm, scheduled_at: e.target.value })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
                />
              </div>
              <button
                type="button"
                disabled={!roundForm.company_name || !roundForm.round_name || !roundForm.scheduled_at || createRound.isPending}
                onClick={() => createRound.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                <Plus className="h-4 w-4" /> Schedule Round
              </button>
            </div>

            <div className="space-y-2">
              {(roundsQuery.data ?? []).map((r) => (
                <div
                  key={r.id}
                  onClick={() => setSelectedRoundId(r.id)}
                  className={`flex cursor-pointer items-center justify-between rounded-xl border p-3.5 transition ${
                    selectedRoundId === r.id ? "border-indigo-500 bg-indigo-950/30" : "border-slate-800 bg-slate-900/70 hover:border-slate-700"
                  }`}
                >
                  <div>
                    <p className="text-sm font-semibold text-white">{r.company_name} — {r.round_name}</p>
                    <p className="text-xs text-slate-400">
                      {new Date(r.scheduled_at).toLocaleString()} · <span className="capitalize">{r.round_type.replace("_", " ")}</span>
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); deleteRound.mutate(r.id); }}
                    className="rounded p-1.5 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-7">
            {!scheduleQuery.data ? (
              <p className="text-sm text-slate-400">
                Select or create an interview round to generate a prioritized daily prep schedule from your Coding Bank and STAR Stories.
              </p>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div>
                    <h3 className="text-base font-semibold text-white">
                      {scheduleQuery.data.round.company_name} — {scheduleQuery.data.round.round_name}
                    </h3>
                    <p className="text-xs text-indigo-300">{scheduleQuery.data.days_until} day(s) until interview</p>
                  </div>
                </div>
                {scheduleQuery.data.items.length === 0 ? (
                  <p className="text-xs text-slate-400">Add coding problems or STAR stories to populate this prep schedule.</p>
                ) : (
                  <div className="space-y-2">
                    {scheduleQuery.data.items.map((item) => (
                      <div key={`${item.item_type}-${item.item_id}`} className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2.5">
                        <div>
                          <span className="mr-2 rounded bg-indigo-500/20 px-2 py-0.5 text-[11px] font-semibold text-indigo-300">
                            {item.day_label}
                          </span>
                          <span className="text-sm font-medium text-white">{item.title}</span>
                          <p className="mt-0.5 text-xs text-slate-400">{item.category} · {item.priority_reason}</p>
                        </div>
                        <span className="text-xs text-slate-300">Conf: {item.confidence}/5</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 2. Coding Problem Bank (SM-2) */}
      {subTab === "coding" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-3 lg:col-span-4">
            <h3 className="text-sm font-semibold text-white">Save Coding / Design Problem</h3>
            <input
              type="text"
              placeholder="Problem title (e.g. LRU Cache)"
              value={probForm.title}
              onChange={(e) => setProbForm({ ...probForm, title: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
            <div className="grid grid-cols-2 gap-2">
              <input
                type="text"
                placeholder="Pattern (e.g. Sliding Window)"
                value={probForm.pattern}
                onChange={(e) => setProbForm({ ...probForm, pattern: e.target.value })}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
              />
              <select
                value={probForm.difficulty}
                onChange={(e) => setProbForm({ ...probForm, difficulty: e.target.value as any })}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
            <input
              type="text"
              placeholder="Complexity (e.g. O(n) time, O(1) space)"
              value={probForm.complexity_notes}
              onChange={(e) => setProbForm({ ...probForm, complexity_notes: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <textarea
              rows={3}
              placeholder="Mistakes / key takeaway..."
              value={probForm.mistakes_log}
              onChange={(e) => setProbForm({ ...probForm, mistakes_log: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 text-xs text-slate-100"
            />
            <button
              type="button"
              disabled={!probForm.title || createProblem.isPending}
              onClick={() => createProblem.mutate()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" /> Save Problem
            </button>
          </div>

          <div className="space-y-3 lg:col-span-8">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">Spaced Repetition Queue</h3>
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input type="checkbox" checked={dueOnly} onChange={(e) => setDueOnly(e.target.checked)} />
                Show due for review only
              </label>
            </div>
            {(problemsQuery.data ?? []).map((p) => (
              <div key={p.id} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-semibold text-white">{p.title}</h4>
                    <p className="text-xs text-slate-400">
                      {p.pattern} · {p.difficulty} {p.complexity_notes ? `· ${p.complexity_notes}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-slate-300">
                      Interval: {p.interval_days}d · Next: {new Date(p.next_review_at).toLocaleDateString()}
                    </span>
                    <button
                      type="button"
                      onClick={() => deleteProblem.mutate(p.id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                {p.mistakes_log && <p className="mt-2 text-xs text-amber-300/90">Note: {p.mistakes_log}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <span className="text-[11px] text-slate-400">SM-2 Review:</span>
                  {[
                    { q: 1, label: "Forgot (1d)" },
                    { q: 3, label: "Hard" },
                    { q: 4, label: "Good" },
                    { q: 5, label: "Easy" },
                  ].map((btn) => (
                    <button
                      key={btn.q}
                      type="button"
                      onClick={() => reviewProblem.mutate({ id: p.id, quality: btn.q })}
                      className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                    >
                      {btn.label}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 3. STAR Story Bank */}
      {subTab === "stories" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-2.5 lg:col-span-5">
            <h3 className="text-sm font-semibold text-white">Add STAR Story</h3>
            <input
              type="text"
              placeholder="Story title"
              value={storyForm.title}
              onChange={(e) => setStoryForm({ ...storyForm, title: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
            <select
              value={storyForm.competency}
              onChange={(e) => setStoryForm({ ...storyForm, competency: e.target.value })}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value="Ownership">Ownership</option>
              <option value="Leadership">Leadership</option>
              <option value="Conflict">Conflict Resolution</option>
              <option value="Failure">Failure & Learning</option>
              <option value="Architecture">System Architecture</option>
              <option value="Impact">Customer Impact</option>
            </select>
            {(["situation", "task", "action", "result"] as const).map((field) => (
              <textarea
                key={field}
                rows={2}
                placeholder={field.toUpperCase()}
                value={storyForm[field]}
                onChange={(e) => setStoryForm({ ...storyForm, [field]: e.target.value })}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-100"
              />
            ))}
            <button
              type="button"
              disabled={!storyForm.title || !storyForm.situation || !storyForm.result || createStory.isPending}
              onClick={() => createStory.mutate()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
            >
              <Plus className="h-4 w-4" /> Save Story
            </button>
          </div>

          <div className="space-y-3 lg:col-span-7">
            {(storiesQuery.data ?? []).map((s) => (
              <div key={s.id} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-semibold text-white">{s.title}</h4>
                    <span className="mt-1 inline-block rounded bg-indigo-500/15 px-2 py-0.5 text-[11px] text-indigo-300">
                      {s.competency}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => markPracticed.mutate(s.id)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-emerald-500"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" /> Practiced
                    </button>
                    <button
                      type="button"
                      onClick={() => deleteStory.mutate(s.id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <p className="mt-2 text-xs text-slate-300"><strong>R:</strong> {s.result}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
