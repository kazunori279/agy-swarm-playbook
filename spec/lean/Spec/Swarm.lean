namespace Spec.Swarm

/-!
# Swarm Playbook Specification Model

Formalizes the rules, scripts, and numeric limits in:
- `.agents/skills/swarm-playbook/SKILL.md` ("Order of work", "Limits", "Start",
  "Every time you wake up")
- `.agents/skills/swarm-playbook/scripts/claim.sh` (and the label-sort claim it replaced), `release.sh`,
  `ready.sh`, `land.sh`, and the limits in
  `scripts/ux_sweep.py`
- `tools/swarm-dash/health.py` `DEFAULTS`
-/

-- ============================================================================
-- 1. Numeric limits across SKILL.md, scripts/ux_sweep.py, scripts/land.sh, and health.py
-- ============================================================================

namespace SkillLimits
-- SKILL.md Start #4 & Limits (Ramp-up): "Add one issue worker per ready issue, at most 12 at the start"
def startMaxWorkers : Nat := 12
-- SKILL.md Limits (Ramp-up): "Add at most 6 more every 10 minutes"
def rampAddMax : Nat := 6
-- SKILL.md Limits (Ramp-up): "Add at most 6 more every 10 minutes"
def rampWindowMin : Nat := 10
-- SKILL.md Wakeup #1: "A worker that posts `[retire]` has landed 5 issues: kill it and add a fresh one"
def retireAfterLanded : Nat := 5
-- SKILL.md Wakeup #2: "When two workers report `blocked by #N` for the same N, or `#N` got
-- `[reviewed] #N approve` more than 30 minutes ago with no `[merged] #N`, take it over"
def blockedReportsForTakeover : Nat := 2
-- SKILL.md Wakeup #2: "`#N` got `[reviewed] #N approve` more than 30 minutes ago with no `[merged] #N`"
def approvedTakeoverMin : Nat := 30
-- SKILL.md Wakeup #3: "Keep one reviewer; add `reviewer-2` while more than 10 issue workers are busy."
def secondReviewerBusyThreshold : Nat := 10
-- SKILL.md Limits (Ceiling): "At most 30 agents alive in all, sweep agents included; keep the
-- swarm to about 20 while a sweep runs."
def teamCeiling : Nat := 30
-- SKILL.md Limits (Ceiling): "keep the swarm to about 20 while a sweep runs."
def nominalSweepSwarmTarget : Nat := 20
-- SKILL.md Limits (Sweeps): "At most one per 80 minutes (30 when no issue is ready)."
def sweepGapMin : Nat := 80
-- SKILL.md Limits (Sweeps): "At most one per 80 minutes (30 when no issue is ready)."
def sweepEmptyGapMin : Nat := 30
end SkillLimits

namespace UxSweepLimits
-- scripts/ux_sweep.py line 13 & 41: "starts one test agent per journey group (at most `agents`, default 10"
def agents : Nat := 10
-- scripts/ux_sweep.py line 13 & 42: "`after_seeds`, default 5, once the seed backlog is done"
def afterSeeds : Nat := 5
-- scripts/ux_sweep.py line 23 & 43: "Each agent gets `minutes` (25)"
def minutes : Nat := 25
-- scripts/ux_sweep.py line 206: `asyncio.wait_for(..., SECONDS + 60)`
def timeoutGraceS : Nat := 60
-- scripts/ux_sweep.py line 19 & 44: "At most one sweep per `gap_minutes` (80)"
def gapMinutes : Nat := 80
-- scripts/ux_sweep.py line 19 & 45: "or per `empty_gap_minutes` (30) when no issue is ready."
def emptyGapMinutes : Nat := 30
-- scripts/ux_sweep.py line 22 & 46: "At most `per_hour` (15) new ux-found issues per hour across all agents."
def perHour : Nat := 15
end UxSweepLimits

namespace HealthDefaults
-- tools/swarm-dash/health.py DEFAULTS line 10: `"active_s": 300,  # a member with a model step this recently is working`
def activeS : Nat := 300
-- tools/swarm-dash/health.py DEFAULTS line 11: `"queue_stalled_min": 60,  # no landing for this long while issues are ready`
def queueStalledMin : Nat := 60
-- tools/swarm-dash/health.py DEFAULTS line 12: `"approved_unmerged_min": 30,  # SKILL.md: take over an approved branch after 30 min`
def approvedUnmergedMin : Nat := 30
-- tools/swarm-dash/health.py DEFAULTS line 13: `"stale_claim_min": 45,  # claimed, no [review] post`
def staleClaimMin : Nat := 45
-- tools/swarm-dash/health.py DEFAULTS line 14: `"idle_min": 10,  # worker with no step and no claim while issues are ready`
def idleMin : Nat := 10
-- tools/swarm-dash/health.py DEFAULTS line 15: `"retire_after": 5,  # SKILL.md: retire a worker after 5 landed issues`
def retireAfter : Nat := 5
-- tools/swarm-dash/health.py DEFAULTS line 16: `"quota_window_min": 10,  # ramp-up rule: < 5 quota errors in the last 10 min`
def quotaWindowMin : Nat := 10
-- tools/swarm-dash/health.py DEFAULTS line 17: `"quota_max": 5,`
def quotaMax : Nat := 5
-- tools/swarm-dash/health.py DEFAULTS line 18: `"team_cap": 30,  # SKILL.md: at most 30 agents alive`
def teamCap : Nat := 30
-- tools/swarm-dash/health.py DEFAULTS line 20: `"conflict_min_attempts": 4,`
def conflictMinAttempts : Nat := 4
-- tools/swarm-dash/health.py DEFAULTS line 21: `"lock_wait_p90_min": 10,`
def lockWaitP90Min : Nat := 10
-- tools/swarm-dash/health.py DEFAULTS line 22: `"lock_min_samples": 3,`
def lockMinSamples : Nat := 3
-- tools/swarm-dash/health.py DEFAULTS line 23: `"sweep_gap_min": 80,  # ux_sweep.py gap, 30 when nothing is ready`
def sweepGapMin : Nat := 80
-- tools/swarm-dash/health.py DEFAULTS line 24: `"sweep_gap_empty_min": 30,`
def sweepGapEmptyMin : Nat := 30
-- tools/swarm-dash/health.py DEFAULTS line 25: `"sweep_grace_min": 20,  # a sweep is due at the gap; alert this much later`
def sweepGraceMin : Nat := 20
-- tools/swarm-dash/health.py DEFAULTS line 26: `"coordinator_silent_min": 45,`
def coordinatorSilentMin : Nat := 45
-- tools/swarm-dash/health.py DEFAULTS line 27: `"telemetry_gap_min": 10,`
def telemetryGapMin : Nat := 10
-- tools/swarm-dash/health.py DEFAULTS line 28: `"stall_min": 15,  # a @coordinator post unanswered this long is a stall`
def stallMin : Nat := 15
-- tools/swarm-dash/health.py DEFAULTS line 29: `"finished_after_h": 6,  # no new data for this long: show the run as finished`
def finishedAfterH : Nat := 6
end HealthDefaults

namespace LandLimits
-- scripts/land.sh line 29: `LOCK_WAIT=${LOCK_WAIT:-1800}`
def lockWaitS : Nat := 1800
end LandLimits

-- Shared numbers repeated across SKILL.md, ux_sweep.py, and health.py DEFAULTS agree.
theorem shared_playbook_numbers_agree :
    SkillLimits.retireAfterLanded = HealthDefaults.retireAfter ∧
    SkillLimits.teamCeiling = HealthDefaults.teamCap ∧
    SkillLimits.approvedTakeoverMin = HealthDefaults.approvedUnmergedMin ∧
    SkillLimits.rampWindowMin = HealthDefaults.quotaWindowMin ∧
    SkillLimits.sweepGapMin = UxSweepLimits.gapMinutes ∧
    UxSweepLimits.gapMinutes = HealthDefaults.sweepGapMin ∧
    SkillLimits.sweepEmptyGapMin = UxSweepLimits.emptyGapMinutes ∧
    UxSweepLimits.emptyGapMinutes = HealthDefaults.sweepGapEmptyMin ∧
    SkillLimits.startMaxWorkers ≤ SkillLimits.teamCeiling ∧
    SkillLimits.sweepEmptyGapMin < SkillLimits.sweepGapMin ∧
    UxSweepLimits.afterSeeds ≤ UxSweepLimits.agents := by
  decide

-- SKILL.md Wakeup #2: "`#N` got `[reviewed] #N approve` more than 30 minutes ago with no `[merged] #N`"
def skillApprovedTakeoverDue (elapsedS : Nat) : Bool :=
  decide (elapsedS > SkillLimits.approvedTakeoverMin * 60)

-- health.py line 70: `if now - t >= c["approved_unmerged_min"] * 60:`
def healthApprovedUnmergedAlert (elapsedS : Nat) : Bool :=
  decide (elapsedS ≥ HealthDefaults.approvedUnmergedMin * 60)

-- GAP-S6 witness: strict `>` in SKILL.md vs `>=` in health.py at the exact 30-minute boundary.
theorem approved_unmerged_boundary_disagrees_at_30_min :
    skillApprovedTakeoverDue 1800 = false ∧
    healthApprovedUnmergedAlert 1800 = true := by
  decide

-- SKILL.md Limits (Ramp-up): "only while the model has quota to spare (`swarm{action:\"models\"}`
-- shows `quota_remaining`; stop growing when workers start hitting quota errors)."
-- health.py lines 16-17, 131: `"quota_window_min": 10`, `"quota_max": 5`, `if q >= c["quota_max"]:`
def rampAllowedByQuota
    (maxQuotaErrorsInWindow : Nat) -- GAP: GAP-S6 (1 in SKILL.md literal reading vs 5 in health.py)
    (minQuotaRemaining : Nat)      -- GAP: GAP-S6 ("quota to spare" threshold unspecified)
    (recentQuotaErrors : Nat)
    (quotaRemaining : Nat) : Bool :=
  decide (recentQuotaErrors < maxQuotaErrorsInWindow ∧ quotaRemaining ≥ minQuotaRemaining)

-- GAP-S6 witness: 1..4 quota errors in 10 minutes stop growth under SKILL.md ("start hitting
-- quota errors") while health.py allows ramp-up until 5 errors.
theorem quota_error_stop_threshold_disagrees :
    rampAllowedByQuota 1 1 1 100 = false ∧
    rampAllowedByQuota HealthDefaults.quotaMax 1 1 100 = true ∧
    rampAllowedByQuota HealthDefaults.quotaMax 1 4 100 = true := by
  decide

-- ============================================================================
-- 2. Readiness and Order of Work (SKILL.md, scripts/ready.sh, scripts/ux_sweep.py)
-- ============================================================================

structure Issue where
  number : Nat
  isOpen : Bool
  hasSpecGap : Bool
  claimedLabels : List String
  isOwnerRequest : Bool
  isRegression : Bool
  isUxFound : Bool
  priorityLabels : List Nat        -- subset of {0, 1, 2} corresponding to P0, P1, P2
  blockedByLines : List (List Nat) -- each element is one `Blocked by: ...` line's issue numbers
  deriving DecidableEq, Repr

-- SKILL.md line 19 says "`Blocked by: #N` lines are the dependencies" (plural), whereas ready.sh
-- (`re.search(r"^Blocked by:(.*)$", ..., re.M)`) and ux_sweep.py (`next(... if x.startswith("Blocked by:"))`)
-- inspect only the first `Blocked by:` line.
inductive BlockedByLineScope where
  | firstLineOnly
  | allLines
  deriving DecidableEq, Repr

-- SKILL.md intro ("`Blocked by: #N` lines are the dependencies") vs scripts/ready.sh line 27
-- (`m = re.search(r"^Blocked by:(.*)$", i["body"] or "", re.M)`).
def issueBlockers
    (lineScope : BlockedByLineScope) -- GAP: GAP-S2
    (i : Issue) : List Nat :=
  match lineScope with
  | .firstLineOnly =>
      match i.blockedByLines with
      | []      => []
      | l :: _  => l
  | .allLines => i.blockedByLines.foldr (· ++ ·) []

-- scripts/ready.sh lines 24-31:
-- "An issue is ready when it is open, has no claimed:* or spec-gap label, and every issue named
-- in its \"Blocked by:\" line is closed." (`if blockers - closed: continue`)
def readyShIsReady (closedIssues : List Nat) (i : Issue) : Bool :=
  i.isOpen &&
  !i.hasSpecGap &&
  i.claimedLabels.isEmpty &&
  (issueBlockers .firstLineOnly i).all (fun b => closedIssues.contains b)

-- scripts/ux_sweep.py lines 129-145 (`queue()`):
-- checks `if {int(x) for x in re.findall(r"#(\d+)", line)} & open_: continue`
def uxSweepIsReady (openIssues : List Nat) (i : Issue) : Bool :=
  i.isOpen &&
  !i.hasSpecGap &&
  i.claimedLabels.isEmpty &&
  (issueBlockers .firstLineOnly i).all (fun b => !openIssues.contains b)

-- Parameterized readiness capturing SKILL.md's multi-line vs single-line and closed-set check.
def specIsReady
    (lineScope : BlockedByLineScope) -- GAP: GAP-S2
    (closedIssues : List Nat)
    (i : Issue) : Bool :=
  i.isOpen &&
  !i.hasSpecGap &&
  i.claimedLabels.isEmpty &&
  (issueBlockers lineScope i).all (fun b => closedIssues.contains b)

-- SKILL.md Order of work: "`spec-gap` issues are never worked on: they wait for the owner."
theorem spec_gap_issue_never_ready (closed openSet : List Nat) (i : Issue)
    (hGap : i.hasSpecGap = true) :
    readyShIsReady closed i = false ∧ uxSweepIsReady openSet i = false := by
  simp [readyShIsReady, uxSweepIsReady, hGap]

-- SKILL.md & ready.sh: an already claimed issue is never ready.
theorem claimed_issue_never_ready (closed openSet : List Nat) (i : Issue)
    (c : String) (cs : List String) (hClaim : i.claimedLabels = c :: cs) :
    readyShIsReady closed i = false ∧ uxSweepIsReady openSet i = false := by
  simp [readyShIsReady, uxSweepIsReady, hClaim]

theorem all_congr_on_list {α : Type} (xs : List α) (p q : α → Bool)
    (h : ∀ x ∈ xs, p x = q x) :
    xs.all p = xs.all q := by
  induction xs with
  | nil => rfl
  | cons x rest ih =>
      simp only [List.all_cons]
      have hx : p x = q x := h x (by simp)
      have hrest : rest.all p = rest.all q := ih (fun y hy => h y (by simp [hy]))
      rw [hx, hrest]

-- Corrected equivalence theorem (GAP-S2): ready.sh and ux_sweep.py agree on readiness WHEN every
-- blocker on the first `Blocked by:` line is partitioned cleanly between `openIssues` and `closedIssues`.
theorem readySh_agrees_with_uxSweep_when_blockers_partitioned
    (openIssues closedIssues : List Nat) (i : Issue)
    (hPart : ∀ b ∈ issueBlockers .firstLineOnly i,
      closedIssues.contains b = !openIssues.contains b) :
    readyShIsReady closedIssues i = uxSweepIsReady openIssues i := by
  unfold readyShIsReady uxSweepIsReady
  have hAll :
      (issueBlockers .firstLineOnly i).all (fun b => closedIssues.contains b) =
      (issueBlockers .firstLineOnly i).all (fun b => !openIssues.contains b) :=
    all_congr_on_list _ _ _ hPart
  rw [hAll]

-- GAP-S2 witness 1: when a blocker number (#99, e.g. a PR number or closed issue beyond limit 1000)
-- is in neither `openIssues` nor `closedIssues`, ready.sh says NOT ready while ux_sweep.py says READY.
theorem readySh_and_uxSweep_disagree_on_unlisted_blocker :
    let i : Issue :=
      { number := 1, isOpen := true, hasSpecGap := false, claimedLabels := [],
        isOwnerRequest := false, isRegression := false, isUxFound := false,
        priorityLabels := [1], blockedByLines := [[99]] }
    readyShIsReady [] i = false ∧
    uxSweepIsReady [1] i = true := by
  decide

-- GAP-S2 witness 2: when an issue has two `Blocked by:` lines (#1 closed, #2 open),
-- ready.sh (`firstLineOnly`) marks it READY while `allLines` marks it BLOCKED.
theorem multiline_blocked_by_disagrees :
    let i : Issue :=
      { number := 3, isOpen := true, hasSpecGap := false, claimedLabels := [],
        isOwnerRequest := false, isRegression := false, isUxFound := false,
        priorityLabels := [1], blockedByLines := [[1], [2]] }
    readyShIsReady [1] i = true ∧
    specIsReady .allLines [1] i = false := by
  decide

-- SKILL.md "Order of work" & scripts/ready.sh `rank(i)` (lines 14-21):
-- "Owner requests (`owner-request`) first, then `regression`, then the backlog by priority label
-- (`P0`, `P1`, `P2`) respecting `Blocked by:`. `ux-found` issues rank with the backlog of the same
-- priority (P1 with P1); P2 `ux-found` comes after the P2 backlog."
def effectivePriority
    (unlabeledDefault : Nat := 2) -- GAP: GAP-S2 (ready.sh defaults unlabeled priority to 2)
    (i : Issue) : Nat :=
  if i.priorityLabels.contains 0 then 0
  else if i.priorityLabels.contains 1 then 1
  else if i.priorityLabels.contains 2 then 2
  else unlabeledDefault

-- scripts/ready.sh `rank(i)` tier calculation, parameterized by whether P0/P1/P2 sub-orders
-- `owner-request` and `regression` (which SKILL.md leaves undecided and ready.sh sets to `false`).
def issueTier
    (subOrderTopCategoriesByPriority : Bool := false) -- GAP: GAP-S2
    (unlabeledDefault : Nat := 2)                     -- GAP: GAP-S2
    (i : Issue) : Nat :=
  let pri := effectivePriority unlabeledDefault i
  if i.isOwnerRequest then
    if subOrderTopCategoriesByPriority then pri else 0
  else if i.isRegression then
    if subOrderTopCategoriesByPriority then 3 + pri else 1
  else
    let base := if subOrderTopCategoriesByPriority then 6 else 2
    base + pri * 2 + (if pri == 2 && i.isUxFound then 1 else 0)

-- scripts/ready.sh lines 15-20:
-- `if "owner-request" in names: tier = 0`
-- `elif "regression" in names: tier = 1`
-- `else: pri = ...; tier = 2 + pri * 2 + (1 if pri == 2 and "ux-found" in names else 0)`
def readyShTier (i : Issue) : Nat :=
  issueTier false 2 i

-- ready.sh line 21: `return (tier, i["number"])` (tie-break within a tier, undecided in SKILL.md).
def readyShRankLt (a b : Issue) : Bool :=
  decide (readyShTier a < readyShTier b ∨ (readyShTier a = readyShTier b ∧ a.number < b.number))

theorem readyShRankLt_irrefl (a : Issue) :
    readyShRankLt a a = false := by
  simp [readyShRankLt]

theorem readyShRankLt_trans (a b c : Issue)
    (hab : readyShRankLt a b = true)
    (hbc : readyShRankLt b c = true) :
    readyShRankLt a c = true := by
  simp only [readyShRankLt, decide_eq_true_eq] at hab hbc ⊢
  rcases hab with hab1 | ⟨habEq, habNum⟩ <;> rcases hbc with hbc1 | ⟨hbcEq, hbcNum⟩
  · exact Or.inl (Nat.lt_trans hab1 hbc1)
  · rw [← hbcEq]; exact Or.inl hab1
  · rw [habEq]; exact Or.inl hbc1
  · exact Or.inr ⟨habEq.trans hbcEq, Nat.lt_trans habNum hbcNum⟩

-- Total ordering theorem: on distinct issue numbers (every GitHub issue has a unique number),
-- `readyShRankLt` is trichotomous / total.
theorem readyShRankLt_total_on_distinct_numbers (a b : Issue) (hNe : a.number ≠ b.number) :
    readyShRankLt a b = true ∨ readyShRankLt b a = true := by
  simp only [readyShRankLt, decide_eq_true_eq]
  by_cases hlt : readyShTier a < readyShTier b
  · exact Or.inl (Or.inl hlt)
  · by_cases hgt : readyShTier b < readyShTier a
    · exact Or.inr (Or.inl hgt)
    · have hEq : readyShTier a = readyShTier b := Nat.le_antisymm (Nat.not_lt.mp hgt) (Nat.not_lt.mp hlt)
      have hNum : a.number < b.number ∨ b.number < a.number :=
        Nat.lt_or_gt_of_ne hNe
      rcases hNum with h1 | h2
      · exact Or.inl (Or.inr ⟨hEq, h1⟩)
      · exact Or.inr (Or.inr ⟨hEq.symm, h2⟩)

def mkSampleIssue (num : Nat) (owner reg ux : Bool) (pris : List Nat) : Issue :=
  { number := num, isOpen := true, hasSpecGap := false, claimedLabels := [],
    isOwnerRequest := owner, isRegression := reg, isUxFound := ux,
    priorityLabels := pris, blockedByLines := [] }

-- SKILL.md "Order of work" category hierarchy holds in ready.sh:
-- owner-request < regression < P0 backlog = P0 ux-found < P1 backlog = P1 ux-found
-- < P2 backlog < P2 ux-found.
theorem readySh_respects_skill_category_hierarchy :
    let owner := mkSampleIssue 10 true false false [2]
    let reg   := mkSampleIssue 11 false true false [2]
    let p0b   := mkSampleIssue 12 false false false [0]
    let p0ux  := mkSampleIssue 13 false false true  [0]
    let p1b   := mkSampleIssue 14 false false false [1]
    let p1ux  := mkSampleIssue 15 false false true  [1]
    let p2b   := mkSampleIssue 16 false false false [2]
    let p2ux  := mkSampleIssue 17 false false true  [2]
    readyShTier owner < readyShTier reg ∧
    readyShTier reg < readyShTier p0b ∧
    readyShTier p0b = readyShTier p0ux ∧
    readyShTier p0ux < readyShTier p1b ∧
    readyShTier p1b = readyShTier p1ux ∧
    readyShTier p1ux < readyShTier p2b ∧
    readyShTier p2b < readyShTier p2ux := by
  decide

-- GAP-S2 witness 3: ready.sh ranks an earlier P2 regression ahead of a later P0 regression,
-- and ranks an unlabeled issue ahead of a P2 `ux-found` issue.
theorem readySh_ignores_priority_within_regression_and_defaults_unlabeled_to_backlog_P2 :
    let regP2 := mkSampleIssue 10 false true false [2]
    let regP0 := mkSampleIssue 11 false true false [0]
    let unlabeled := mkSampleIssue 20 false false false []
    let p2ux      := mkSampleIssue 19 false false true [2]
    readyShRankLt regP2 regP0 = true ∧
    readyShRankLt unlabeled p2ux = true := by
  decide

-- ============================================================================
-- 3. Claiming Protocol: the label-sort claim (claim.sh before the fix for #10)
-- ============================================================================

-- Lexicographic ordering on character lists, matching Python `sorted()` on strings in claim.sh.
def lexLtChars : List Char → List Char → Bool
  | [], [] => false
  | [], _ :: _ => true
  | _ :: _, [] => false
  | c1 :: s1, c2 :: s2 =>
      if c1.toNat < c2.toNat then true
      else if c2.toNat < c1.toNat then false
      else lexLtChars s1 s2

def strLt (a b : String) : Bool :=
  lexLtChars a.toList b.toList

theorem lexLtChars_irrefl : ∀ cs : List Char, lexLtChars cs cs = false
  | [] => rfl
  | c :: cs => by
      simp only [lexLtChars, Nat.lt_irrefl, ↓reduceIte]
      exact lexLtChars_irrefl cs

theorem strLt_irrefl (s : String) : strLt s s = false :=
  lexLtChars_irrefl s.toList

theorem lexLtChars_trans :
    ∀ a b c : List Char, lexLtChars a b = true → lexLtChars b c = true → lexLtChars a c = true
  | [], [], _ => fun h _ => by simp [lexLtChars] at h
  | [], _ :: _, [] => fun _ h => by simp [lexLtChars] at h
  | [], _ :: _, _ :: _ => fun _ _ => rfl
  | _ :: _, [], _ => fun h _ => by simp [lexLtChars] at h
  | _ :: _, _ :: _, [] => fun _ h => by simp [lexLtChars] at h
  | c1 :: s1, c2 :: s2, c3 :: s3 => by
      intro hab hbc
      simp only [lexLtChars] at hab hbc ⊢
      by_cases h12 : c1.toNat < c2.toNat
      · simp only [h12, ↓reduceIte] at hab
        by_cases h23 : c2.toNat < c3.toNat
        · have h13 : c1.toNat < c3.toNat := Nat.lt_trans h12 h23
          simp [h13]
        · simp only [h23, ↓reduceIte] at hbc
          by_cases h32 : c3.toNat < c2.toNat
          · simp [h32] at hbc
          · have hEq23 : c2.toNat = c3.toNat := Nat.le_antisymm (Nat.not_lt.mp h32) (Nat.not_lt.mp h23)
            rw [← hEq23]
            simp [h12]
      · simp only [h12, ↓reduceIte] at hab
        by_cases h21 : c2.toNat < c1.toNat
        · simp [h21] at hab
        · have hEq12 : c1.toNat = c2.toNat :=
            Nat.le_antisymm (Nat.not_lt.mp h12) (Nat.not_lt.mp h21) |> Eq.symm
          simp only [h21, ↓reduceIte] at hab
          rw [hEq12]
          by_cases h23 : c2.toNat < c3.toNat
          · simp [h23]
          · simp only [h23, ↓reduceIte] at hbc ⊢
            by_cases h32 : c3.toNat < c2.toNat
            · simp [h32] at hbc
            · simp only [h32, ↓reduceIte] at hbc ⊢
              exact lexLtChars_trans s1 s2 s3 hab hbc

theorem strLt_trans (a b c : String) :
    strLt a b = true → strLt b c = true → strLt a c = true :=
  lexLtChars_trans a.toList b.toList c.toList

theorem char_eq_of_toNat_eq {c1 c2 : Char} (h : c1.toNat = c2.toNat) : c1 = c2 := by
  cases c1 with
  | mk v1 p1 =>
    cases c2 with
    | mk v2 p2 =>
      cases v1 with
      | ofBitVec bv1 =>
        cases v2 with
        | ofBitVec bv2 =>
          cases bv1 with
          | ofFin f1 =>
            cases bv2 with
            | ofFin f2 =>
              cases f1 with
              | mk n1 lt1 =>
                cases f2 with
                | mk n2 lt2 =>
                  change n1 = n2 at h
                  subst h
                  rfl

theorem lexLtChars_trichotomous :
    ∀ a b : List Char, lexLtChars a b = true ∨ a = b ∨ lexLtChars b a = true
  | [], [] => Or.inr (Or.inl rfl)
  | [], _ :: _ => Or.inl rfl
  | _ :: _, [] => Or.inr (Or.inr rfl)
  | c1 :: s1, c2 :: s2 => by
      simp only [lexLtChars]
      by_cases h12 : c1.toNat < c2.toNat
      · have hNot21 : ¬ (c2.toNat < c1.toNat) := Nat.lt_asymm h12
        simp [h12]
      · by_cases h21 : c2.toNat < c1.toNat
        · simp [h12, h21]
        · have hNatEq : c1.toNat = c2.toNat :=
            Nat.le_antisymm (Nat.not_lt.mp h21) (Nat.not_lt.mp h12)
          have hCharEq : c1 = c2 := char_eq_of_toNat_eq hNatEq
          subst hCharEq
          simp only [Nat.lt_irrefl, ↓reduceIte]
          rcases lexLtChars_trichotomous s1 s2 with hlt | rfl | hgt
          · exact Or.inl hlt
          · exact Or.inr (Or.inl rfl)
          · exact Or.inr (Or.inr hgt)

theorem strLt_trichotomous (a b : String) :
    strLt a b = true ∨ a = b ∨ strLt b a = true := by
  rcases lexLtChars_trichotomous a.toList b.toList with hlt | hEq | hgt
  · exact Or.inl hlt
  · exact Or.inr (Or.inl (String.ext_iff.mpr hEq))
  · exact Or.inr (Or.inr hgt)

-- scripts/claim.sh lines 27-30:
-- `names = sorted(l["name"][8:] for l in json.load(sys.stdin)["labels"] if l["name"].startswith("claimed:"))`
-- `print(names[0] if names else "")`
def minString? : List String → Option String
  | []      => none
  | [x]     => some x
  | x :: y :: rest =>
      match minString? (y :: rest) with
      | none   => some x
      | some m => if strLt x m then some x else some m

theorem minString_mem : ∀ (xs : List String) (m : String),
    minString? xs = some m → m ∈ xs
  | [], _, h => by simp [minString?] at h
  | [x], m, h => by simp [minString?] at h; subst h; simp
  | x :: y :: rest, m, h => by
      unfold minString? at h
      cases hm : minString? (y :: rest) with
      | none =>
          rw [hm] at h
          simp at h; subst h; simp
      | some m' =>
          rw [hm] at h
          have hm' : m' ∈ y :: rest := minString_mem (y :: rest) m' hm
          by_cases hlt : strLt x m' = true
          · simp [hlt] at h; subst h; simp
          · simp [hlt] at h; subst h; simp [hm']

theorem minString_is_some_of_ne_nil : ∀ (xs : List String),
    xs ≠ [] → ∃ m, minString? xs = some m
  | [], h => absurd rfl h
  | [x], _ => ⟨x, rfl⟩
  | x :: y :: rest, _ => by
      obtain ⟨m', hm'⟩ := minString_is_some_of_ne_nil (y :: rest) (by simp)
      unfold minString?
      rw [hm']
      by_cases hlt : strLt x m' = true
      · exact ⟨x, by simp [hlt]⟩
      · exact ⟨m', by simp [hlt]⟩

theorem minString_le_all : ∀ (xs : List String) (m : String),
    minString? xs = some m → ∀ z ∈ xs, m = z ∨ strLt m z = true
  | [], _, h => by simp [minString?] at h
  | [x], m, h => by
      simp [minString?] at h
      subst h
      intro z hz
      simp at hz
      exact Or.inl hz.symm
  | x :: y :: rest, m, h => by
      unfold minString? at h
      cases hm : minString? (y :: rest) with
      | none =>
          obtain ⟨m', hm'⟩ := minString_is_some_of_ne_nil (y :: rest) (by simp)
          rw [hm] at hm'; cases hm'
      | some m' =>
          rw [hm] at h
          have ih := minString_le_all (y :: rest) m' hm
          by_cases hlt : strLt x m' = true
          · simp [hlt] at h; subst x
            intro z hz
            rw [List.mem_cons] at hz
            rcases hz with rfl | hzRest
            · exact Or.inl rfl
            · rcases ih z hzRest with rfl | hm'z
              · exact Or.inr hlt
              · exact Or.inr (strLt_trans m m' z hlt hm'z)
          · simp [hlt] at h; subst m'
            intro z hz
            rw [List.mem_cons] at hz
            rcases hz with rfl | hzRest
            · rcases strLt_trichotomous z m with hzm | hEq | hmz
              · exact absurd hzm hlt
              · exact Or.inl hEq.symm
              · exact Or.inr hmz
            · exact ih z hzRest

-- claim.sh before #10 was fixed, lines 24-39:
-- Each claimant adds `claimed:$name` at `tAdd`, sleeps 2s (`tRead = tAdd + sleepS`), reads the
-- current `claimed:*` labels, wins (exits 0, keeping its label) iff `minString? == some $name`,
-- and otherwise removes `claimed:$name` at `tRead` and exits 1.
structure ClaimAttempt where
  worker : String
  tAdd : Nat
  sleepS : Nat := 2
  deriving DecidableEq, Repr

def ClaimAttempt.tRead (a : ClaimAttempt) : Nat :=
  a.tAdd + a.sleepS

def claimLabelsAtFuel (initial : List String) (attempts : List ClaimAttempt) :
    Nat → Nat → List String
  | 0, t =>
      initial ++
      (attempts.filter (fun b => decide (b.tAdd ≤ t ∧ t ≤ b.tRead))).map ClaimAttempt.worker
  | fuel + 1, t =>
      initial ++
      (attempts.filter fun b =>
        decide (b.tAdd ≤ t) &&
          if decide (b.tRead < t) then
            match minString? (claimLabelsAtFuel initial attempts fuel b.tRead) with
            | some first => first == b.worker
            | none       => false
          else
            true).map ClaimAttempt.worker

-- scripts/claim.sh lines 3-5 & 24-39:
-- "Exits 0 when NAME holds the claim, 1 when another worker holds it (NAME's label is removed).
-- Two workers that claim the same issue at once both see two labels; the name that sorts first
-- keeps it, so exactly one of them wins without talking to anyone."
def claimAttemptWins
    (preCheckUnclaimed : Bool := false) -- GAP: GAP-S1 (`claim.sh` adds label unconditionally)
    (initial : List String)
    (attempts : List ClaimAttempt)
    (a : ClaimAttempt) : Bool :=
  if preCheckUnclaimed && !(claimLabelsAtFuel initial attempts (a.tAdd + 1) a.tAdd).isEmpty then
    false
  else
    match minString? (claimLabelsAtFuel initial attempts (a.tRead + 1) a.tRead) with
    | some first => first == a.worker
    | none       => false

-- When every pair of claimants' `[tAdd, tRead]` windows overlap and `initial = []`,
-- at any claimant `a`'s read time `a.tRead` when all claimants have the same read time
-- ("claim the same issue at once"), `claimLabelsAtFuel` equals all claimants' names and
-- a unique worker wins.
theorem claimLabelsAtFuel_simultaneous
    (attempts : List ClaimAttempt) (tRead : Nat)
    (hSim : ∀ b ∈ attempts, b.tAdd ≤ tRead ∧ b.tRead = tRead) :
    ∀ fuel, claimLabelsAtFuel [] attempts (fuel + 1) tRead = attempts.map ClaimAttempt.worker := by
  intro fuel
  simp only [claimLabelsAtFuel, List.nil_append]
  congr 1
  rw [List.filter_eq_self]
  intro b hb
  obtain ⟨hAdd, hRead⟩ := hSim b hb
  have hNotLt : ¬ (b.tRead < tRead) := by omega
  simp [hAdd, hNotLt]

-- Corrected mutual-exclusion theorem for claim.sh (GAP-S1): under the explicit hypothesis that
-- no pre-existing claim label is present (`initial = []`) and concurrent claimants read before
-- any winner exits (`b.tAdd ≤ tRead ∧ b.tRead = tRead`, i.e. "at once"), exactly one claimant wins.
theorem claim_unique_winner_when_at_once
    (attempts : List ClaimAttempt) (tRead : Nat)
    (hNonEmpty : attempts ≠ [])
    (hSim : ∀ b ∈ attempts, b.tAdd ≤ tRead ∧ b.tRead = tRead) :
    ∃ w : String,
      w ∈ attempts.map ClaimAttempt.worker ∧
      (∀ a ∈ attempts, claimAttemptWins false [] attempts a = (w == a.worker)) := by
  have hNamesNe : attempts.map ClaimAttempt.worker ≠ [] := by
    intro hNil; apply hNonEmpty; exact List.map_eq_nil_iff.mp hNil
  obtain ⟨w, hw⟩ := minString_is_some_of_ne_nil (attempts.map ClaimAttempt.worker) hNamesNe
  refine ⟨w, minString_mem _ w hw, ?_⟩
  intro a ha
  obtain ⟨_, haRead⟩ := hSim a ha
  unfold claimAttemptWins
  simp only [Bool.false_and]
  rw [haRead, claimLabelsAtFuel_simultaneous attempts tRead hSim tRead, hw]
  rfl

-- GAP-S1 witness: without overlap (`dev-2` claims at t=0..2 and wins, then `dev-10` claims at
-- t=3..5; `"dev-10"` sorts before `"dev-2"`), BOTH `claim.sh` invocations exit 0!
theorem claim_sh_allows_double_winner_when_lower_sorted_arrives_late :
    let dev2 : ClaimAttempt := { worker := "dev-2", tAdd := 0, sleepS := 2 }
    let dev10 : ClaimAttempt := { worker := "dev-10", tAdd := 3, sleepS := 2 }
    let trace := [dev2, dev10]
    strLt "dev-10" "dev-2" = true ∧
    claimAttemptWins false [] trace dev2 = true ∧
    claimAttemptWins false [] trace dev10 = true := by
  decide

-- ============================================================================
-- 3b. Claiming Protocol: the ref claim (scripts/claim.sh, scripts/release.sh)
-- ============================================================================

-- scripts/claim.sh (after #10): a claim is the ref `refs/claims/N` on origin. Claiming pushes a
-- commit to it with `--force-with-lease=refs/claims/N:` (create only if absent); releasing
-- deletes it with the lease set to the claimant's own commit (delete only if it is still ours).
-- land.sh releases the lander's claim the same way (release.sh with SWARM_WORKER).
-- Assumptions, not proved here:
-- 1. The Git server applies ref updates one at a time and checks the lease atomically (GitHub
--    rejects a second create with "reference already exists"). claim.sh decides at that push, or
--    at the ls-remote right after a rejected push, and the claim commit depends only on N and the
--    name, so every run, however the workers' steps interleave in time, is some sequence of these
--    operations. This argument is in prose, not in Lean.
-- 2. A worker works on N from its winning claim until its claim is released, and stops then:
--    `release w` means "w has stopped and its ref is deleted" (a worker after landing, or the
--    coordinator after killing w). claimRefTakeover_* below shows what goes wrong without it.
-- "Worker" here is a name: the coordinator claiming for dev-k and dev-k claiming again are the
-- same holder.
inductive ClaimRefOp where
  | claim (worker : String)
  | release (worker : String)
  deriving DecidableEq, Repr

-- `ref` is what origin stores; `holders` are the workers whose last claim.sh call told them they
-- hold the issue (exit 0) and whose claim has not been released since (by assumption 2, the
-- workers working on N).
structure ClaimRefState where
  ref : Option String
  holders : List String
  deriving DecidableEq, Repr

def claimRefStart : ClaimRefState := { ref := none, holders := [] }

-- One operation and what claim.sh reports for it (true = exit 0). A claim on a ref that already
-- holds the claimant's own commit succeeds, so claiming again is harmless.
def claimRefStep (s : ClaimRefState) : ClaimRefOp → ClaimRefState × Bool
  | .claim w =>
      match s.ref with
      | none => ({ ref := some w, holders := w :: s.holders }, true)
      | some h =>
          if h = w then ({ s with holders := if w ∈ s.holders then s.holders else w :: s.holders }, true)
          else (s, false)
  | .release w =>
      if s.ref = some w then ({ ref := none, holders := s.holders.erase w }, true) else (s, false)

def claimRefRun (s : ClaimRefState) : List ClaimRefOp → ClaimRefState
  | [] => s
  | op :: ops => claimRefRun (claimRefStep s op).1 ops

def claimRefResults (s : ClaimRefState) : List ClaimRefOp → List Bool
  | [] => []
  | op :: ops => (claimRefStep s op).2 :: claimRefResults (claimRefStep s op).1 ops

def ClaimRefState.Consistent (s : ClaimRefState) : Prop :=
  s.holders = s.ref.toList

theorem claimRefStep_consistent (s : ClaimRefState) (op : ClaimRefOp) (h : s.Consistent) :
    (claimRefStep s op).1.Consistent := by
  unfold ClaimRefState.Consistent at *
  cases op with
  | claim w =>
      cases hr : s.ref with
      | none => simp [claimRefStep, hr] at h ⊢; simp [h]
      | some x =>
          rw [hr] at h
          by_cases hx : x = w
          · subst hx; simp [claimRefStep, hr, h]
          · simp [claimRefStep, hr, hx, h]
  | release w =>
      by_cases hw : s.ref = some w
      · rw [hw] at h; simp [claimRefStep, hw, h]
      · simp [claimRefStep, hw, h]

theorem claimRefRun_consistent : ∀ (ops : List ClaimRefOp) (s : ClaimRefState),
    s.Consistent → (claimRefRun s ops).Consistent
  | [], _, h => h
  | op :: ops, s, h => claimRefRun_consistent ops _ (claimRefStep_consistent s op h)

-- Safety: after any sequence of claims and releases, by any workers in any order, at most one
-- worker holds the issue. Given assumption 1 this mostly restates the server's create-only
-- update; what the proof adds is that the scripts' rules (claiming again as the holder, release
-- only by the holder) keep `holders` and the ref in step.
theorem claimRef_at_most_one_holder (ops : List ClaimRefOp) :
    (claimRefRun claimRefStart ops).holders.length ≤ 1 := by
  have h := claimRefRun_consistent ops claimRefStart rfl
  unfold ClaimRefState.Consistent at h
  rw [h]
  cases (claimRefRun claimRefStart ops).ref <;> simp

-- Not a fix that refuses everyone: a claim on an unclaimed issue always wins. One step only, not
-- liveness ("some worker eventually takes every ready issue" is not proved).
theorem claimRef_free_claim_wins (s : ClaimRefState) (w : String) (h : s.ref = none) :
    (claimRefStep s (.claim w)).2 = true := by
  simp [claimRefStep, h]

-- A claim on an issue someone else holds always loses and changes nothing.
theorem claimRef_held_claim_loses (s : ClaimRefState) (h v : String)
    (hHeld : s.ref = some h) (hOther : h ≠ v) :
    claimRefStep s (.claim v) = (s, false) := by
  simp [claimRefStep, hHeld, hOther]

-- Only the holder can release.
theorem claimRef_release_by_other_refused (s : ClaimRefState) (h v : String)
    (hHeld : s.ref = some h) (hOther : h ≠ v) :
    claimRefStep s (.release v) = (s, false) := by
  have : s.ref ≠ some v := by rw [hHeld]; simpa using hOther
  simp [claimRefStep, this]

theorem claimRef_results_all_lose (s : ClaimRefState) (h : String) (hHeld : s.ref = some h) :
    ∀ ws : List String, h ∉ ws → claimRefResults s (ws.map ClaimRefOp.claim) = ws.map (fun _ => false)
  | [], _ => rfl
  | w :: ws, hn => by
      have hw : h ≠ w := fun e => hn (e ▸ List.mem_cons_self ..)
      have hws : h ∉ ws := fun m => hn (List.mem_cons_of_mem _ m)
      simp only [List.map, claimRefResults, claimRef_held_claim_loses s h w hHeld hw]
      rw [claimRef_results_all_lose s h hHeld ws hws]

-- Distinct workers claim the same unclaimed issue, in any order and at any times: exactly one
-- wins, the one whose push the server applied first. Unlike the label-sort claim, the order of
-- the names plays no part.
theorem claimRef_exactly_one_winner (w : String) (ws : List String) (hNd : (w :: ws).Nodup) :
    claimRefResults claimRefStart ((w :: ws).map ClaimRefOp.claim) = true :: ws.map (fun _ => false) := by
  have hn : w ∉ ws := (List.nodup_cons.mp hNd).1
  simp only [List.map, claimRefResults, claimRefStep, claimRefStart]
  congr 1
  exact claimRef_results_all_lose _ w rfl ws hn

-- The case that broke the label-sort claim: dev-2 wins, then dev-10 (which sorts first) comes.
theorem claimRef_late_lower_sorted_loses :
    claimRefResults claimRefStart [.claim "dev-2", .claim "dev-10"] = [true, false] := by
  decide

-- Why assumption 2 matters: if the coordinator releases a claim without stopping its worker
-- (SKILL.md Wakeup #2 before the fix), the released worker keeps working while another worker
-- claims the issue. Model the ref and the workers actually working separately.
inductive TakeoverOp where
  | claim (worker : String)
  | release (worker : String)
  | kill (worker : String)
  deriving DecidableEq, Repr

structure TakeoverState where
  ref : Option String
  working : List String
  deriving DecidableEq, Repr

def takeoverStep (s : TakeoverState) : TakeoverOp → TakeoverState
  | .claim w =>
      match s.ref with
      | none => { ref := some w, working := if w ∈ s.working then s.working else w :: s.working }
      | some _ => s
  | .release w => if s.ref = some w then { s with ref := none } else s
  | .kill w => { s with working := s.working.erase w }

def takeoverRun (ops : List TakeoverOp) : TakeoverState :=
  ops.foldl takeoverStep { ref := none, working := [] }

-- Release without kill: dev-3 and dev-9 both work on the issue.
theorem claimRefTakeover_release_without_kill_double_books :
    (takeoverRun [.claim "dev-3", .release "dev-3", .claim "dev-9"]).working = ["dev-9", "dev-3"] := by
  decide

-- Kill first, then release (the rule SKILL.md now states): only dev-9 works on it.
theorem claimRefTakeover_kill_then_release_single :
    (takeoverRun [.claim "dev-3", .kill "dev-3", .release "dev-3", .claim "dev-9"]).working = ["dev-9"] := by
  decide

-- ============================================================================
-- 4. Landing Protocol (scripts/land.sh) and Blocker Takeover (SKILL.md Wakeup #2)
-- ============================================================================

-- scripts/land.sh lines 17-23:
-- "Post [merged] only after it exits 0. Exit codes:
--  0 landed and re-verified, 1 a check failed (nothing pushed),
--  2 the lock was not free within LOCK_WAIT seconds (run again), 3 landed but the re-check
--  failed, 4 main moved and the branch conflicts with it (nothing pushed)"
inductive LandExit where
  | ok0
  | checkFailed1
  | lockTimeout2
  | recheckFailed3
  | conflict4
  deriving DecidableEq, Repr

structure LandAttempt where
  fastFlag : Bool
  preLockRebaseOk : Bool
  preLockFullVerifyOk : Bool
  lockAcquiredWithinWait : Bool
  inLockRebaseOk : Bool
  inLockFastVerifyAndPushOk : Bool
  postPushFullVerifyOk : Bool
  deriving DecidableEq, Repr

structure LandOutcome where
  exitCode : LandExit
  pushedToMain : Bool
  originIssueBranchDeleted : Bool
  lockHeldAtExit : Bool
  mayPostMerged : Bool
  deriving DecidableEq, Repr

-- scripts/land.sh lines 59-101 control-flow state machine ("one landing at a time").
def runLand (a : LandAttempt) : LandOutcome :=
  if !a.preLockRebaseOk then
    { exitCode := .conflict4, pushedToMain := false, originIssueBranchDeleted := false,
      lockHeldAtExit := false, mayPostMerged := false }
  else if !a.fastFlag && !a.preLockFullVerifyOk then
    { exitCode := .checkFailed1, pushedToMain := false, originIssueBranchDeleted := false,
      lockHeldAtExit := false, mayPostMerged := false }
  else if !a.lockAcquiredWithinWait then
    { exitCode := .lockTimeout2, pushedToMain := false, originIssueBranchDeleted := false,
      lockHeldAtExit := false, mayPostMerged := false }
  else if !a.inLockRebaseOk then
    -- lines 75-80: unlocks (`flock -u 9`) and exits 4
    { exitCode := .conflict4, pushedToMain := false, originIssueBranchDeleted := false,
      lockHeldAtExit := false, mayPostMerged := false }
  else if !a.inLockFastVerifyAndPushOk then
    -- lines 82-91: unlocks (`flock -u 9`) and exits 1
    { exitCode := .checkFailed1, pushedToMain := false, originIssueBranchDeleted := false,
      lockHeldAtExit := false, mayPostMerged := false }
  else if !a.postPushFullVerifyOk then
    -- lines 86, 93-99: unlocked, pushed to main, deleted origin/issue-N, recheck failed -> exits 3
    { exitCode := .recheckFailed3, pushedToMain := true, originIssueBranchDeleted := true,
      lockHeldAtExit := false, mayPostMerged := false }
  else
    { exitCode := .ok0, pushedToMain := true, originIssueBranchDeleted := true,
      lockHeldAtExit := false, mayPostMerged := true }

theorem land_never_leaks_merge_lock (a : LandAttempt) :
    (runLand a).lockHeldAtExit = false := by
  unfold runLand
  cases a.preLockRebaseOk <;> cases a.fastFlag <;> cases a.preLockFullVerifyOk <;>
    cases a.lockAcquiredWithinWait <;> cases a.inLockRebaseOk <;>
    cases a.inLockFastVerifyAndPushOk <;> cases a.postPushFullVerifyOk <;> rfl

theorem land_may_post_merged_iff_exit0 (a : LandAttempt) :
    (runLand a).mayPostMerged = true ↔ (runLand a).exitCode = .ok0 := by
  unfold runLand
  cases a.preLockRebaseOk <;> cases a.fastFlag <;> cases a.preLockFullVerifyOk <;>
    cases a.lockAcquiredWithinWait <;> cases a.inLockRebaseOk <;>
    cases a.inLockFastVerifyAndPushOk <;> cases a.postPushFullVerifyOk <;> decide

theorem land_pushed_iff_exit0_or_exit3 (a : LandAttempt) :
    (runLand a).pushedToMain = true ↔
      ((runLand a).exitCode = .ok0 ∨ (runLand a).exitCode = .recheckFailed3) := by
  unfold runLand
  cases a.preLockRebaseOk <;> cases a.fastFlag <;> cases a.preLockFullVerifyOk <;>
    cases a.lockAcquiredWithinWait <;> cases a.inLockRebaseOk <;>
    cases a.inLockFastVerifyAndPushOk <;> cases a.postPushFullVerifyOk <;> decide

theorem land_push_happens_only_inside_acquired_lock (a : LandAttempt)
    (hPush : (runLand a).pushedToMain = true) :
    a.lockAcquiredWithinWait = true ∧
    a.inLockRebaseOk = true ∧
    a.inLockFastVerifyAndPushOk = true ∧
    (runLand a).originIssueBranchDeleted = true := by
  cases h1 : a.preLockRebaseOk
  · simp [runLand, h1] at hPush
  · cases h2 : a.fastFlag <;> cases h3 : a.preLockFullVerifyOk <;>
      cases h4 : a.lockAcquiredWithinWait <;> cases h5 : a.inLockRebaseOk <;>
      cases h6 : a.inLockFastVerifyAndPushOk <;> cases h7 : a.postPushFullVerifyOk <;>
      simp [runLand, h1, h2, h3, h4, h5, h6, h7] at hPush ⊢

-- SKILL.md Wakeup #2 ("Unstick blockers"):
-- "When two workers report `blocked by #N` for the same N, or `#N` got `[reviewed] #N approve`
-- more than 30 minutes ago with no `[merged] #N`, take it over: kill its worker if stuck, remove
-- its `claimed:` label, and add a fresh worker whose first job is to land the approved branch
-- `origin/issue-N` (not to re-implement it)."
structure BlockerIssueState where
  blockedByReports : Nat
  approvedElapsedMin : Option Nat
  mergedPosted : Bool
  pushedToMain : Bool
  originBranchExists : Bool
  workerStuck : Bool -- GAP: GAP-S5 ("if stuck" undefined in SKILL.md; health.py uses 45m stale_claim_min)
  deriving DecidableEq, Repr

-- SKILL.md Wakeup #2 ("Unstick blockers"):
-- "When two workers report `blocked by #N` for the same N, or `#N` got `[reviewed] #N approve`
-- more than 30 minutes ago with no `[merged] #N`, take it over"
def skillTakeoverTriggered (st : BlockerIssueState) : Bool :=
  decide (st.blockedByReports ≥ SkillLimits.blockedReportsForTakeover) ||
  match st.approvedElapsedMin with
  | some mins => decide (mins > SkillLimits.approvedTakeoverMin) && !st.mergedPosted
  | none      => false

-- SKILL.md Wakeup #2 ("Unstick blockers"):
-- "add a fresh worker whose first job is to land the approved branch `origin/issue-N` (not to re-implement it)."
def canLandApprovedOriginBranch (st : BlockerIssueState) : Bool :=
  st.approvedElapsedMin.isSome && !st.pushedToMain && st.originBranchExists

-- Corrected theorem (GAP-S5): SKILL.md's takeover action ("land the approved branch
-- `origin/issue-N` (not to re-implement it)") is valid ONLY under the explicit hypothesis that
-- `#N` has been approved, has not already been pushed, and `origin/issue-N` still exists.
theorem takeover_can_land_when_approved_and_unlanded (st : BlockerIssueState)
    (_hTrig : skillTakeoverTriggered st = true)
    (hApproved : st.approvedElapsedMin.isSome = true)
    (hUnpushed : st.pushedToMain = false)
    (hBranch : st.originBranchExists = true) :
    canLandApprovedOriginBranch st = true := by
  simp [canLandApprovedOriginBranch, hApproved, hUnpushed, hBranch]

-- GAP-S5 witness: takeover fires (a) when 2 workers report `blocked by #N` before `#N` is approved
-- or pushed, and (b) > 30 min after approval when `land.sh` exited 3 (having pushed to main,
-- deleted `origin/issue-N`, forbidden `[merged]`, and allowed filing a P1 regression instead).
theorem takeover_targets_unapproved_or_deleted_exit3_branch :
    let unapprovedBlocker : BlockerIssueState :=
      { blockedByReports := 2, approvedElapsedMin := none, mergedPosted := false,
        pushedToMain := false, originBranchExists := false, workerStuck := false }
    let afterLandExit3 : BlockerIssueState :=
      { blockedByReports := 0, approvedElapsedMin := some 31, mergedPosted := false,
        pushedToMain := true, originBranchExists := false, workerStuck := false }
    skillTakeoverTriggered unapprovedBlocker = true ∧
    canLandApprovedOriginBranch unapprovedBlocker = false ∧
    skillTakeoverTriggered afterLandExit3 = true ∧
    canLandApprovedOriginBranch afterLandExit3 = false := by
  decide

-- ============================================================================
-- 5. Pool Management, Ceiling, Second Reviewer, and Sweeps
--    (SKILL.md Start, Wakeup #1/#3/#4/#5/#6, Limits; scripts/ux_sweep.py; health.py)
-- ============================================================================

-- SKILL.md Start #4: "named `dev-1`, `dev-2`, … (killed names cannot be reused: keep counting up)"
def allocateWorkerIds (lastAllocated : Nat) (count : Nat) : Nat × List Nat :=
  (lastAllocated + count, (List.range count).map (fun k => lastAllocated + 1 + k))

theorem allocated_worker_ids_strictly_above_previous (last count : Nat) :
    let (nextLast, ids) := allocateWorkerIds last count
    nextLast = last + count ∧ ∀ id ∈ ids, last < id := by
  simp only [allocateWorkerIds, true_and]
  intro id hid
  rw [List.mem_map] at hid
  rcases hid with ⟨k, _, rfl⟩
  omega

-- SKILL.md Wakeup #6 ("Clean up"):
-- "When you kill a worker, remove its `claimed:` label from any issue it did not land
-- (`gh issue edit N --remove-label claimed:<name>`)."
def cleanupKilledWorkerClaims (workerName : String) (i : Issue) : Issue :=
  { i with claimedLabels := i.claimedLabels.filter (· != workerName) }

theorem cleanup_removes_worker_claim (workerName : String) (i : Issue) :
    workerName ∉ (cleanupKilledWorkerClaims workerName i).claimedLabels := by
  simp [cleanupKilledWorkerClaims]

-- SKILL.md Wakeup #1 & health.py:
-- "A worker that posts `[retire]` has landed 5 issues: kill it and add a fresh one if work is waiting"
def shouldRetireWorker (landedIssues : Nat) : Bool :=
  decide (landedIssues ≥ SkillLimits.retireAfterLanded)

theorem retire_iff_five_or_more_landed (n : Nat) :
    shouldRetireWorker n = decide (n ≥ HealthDefaults.retireAfter) := by
  rfl

-- SKILL.md Wakeup #1 ("Fill the pool"):
-- "Run `ready.sh`. While ready issues outnumber idle workers, add workers (ramp-up below),
-- claiming each one's first issue for it before the `add`. A worker that posts `[idle]` found
-- nothing ready: kill it."
inductive IdleEvaluationOrder where
  | killPostedIdleBeforeComparing
  | compareBeforeKillingPostedIdle
  deriving DecidableEq, Repr

-- SKILL.md Wakeup #1 ("Fill the pool"):
-- "While ready issues outnumber idle workers, add workers (ramp-up below), claiming each one's
-- first issue for it before the `add`. A worker that posts `[idle]` found nothing ready: kill it."
def desiredNewWorkersForPool
    (evalOrder : IdleEvaluationOrder) -- GAP: GAP-S6
    (readyCount : Nat)
    (otherIdleWorkers : Nat) -- GAP: GAP-S6 ("idle workers" not defined in SKILL.md; health.py uses 10m)
    (postedIdleWorkers : Nat) : Nat :=
  let effectiveIdle :=
    match evalOrder with
    | .killPostedIdleBeforeComparing  => otherIdleWorkers
    | .compareBeforeKillingPostedIdle => otherIdleWorkers + postedIdleWorkers
  readyCount - effectiveIdle

-- GAP-S6 witness: with 1 ready issue and 1 worker that posted `[idle]`, counting the `[idle]`
-- worker before killing it adds 0 workers and kills the 1 worker, leaving the ready issue unstaffed.
theorem pool_fill_unstaffed_when_posted_idle_counted_before_kill :
    desiredNewWorkersForPool .compareBeforeKillingPostedIdle 1 0 1 = 0 ∧
    desiredNewWorkersForPool .killPostedIdleBeforeComparing 1 0 1 = 1 := by
  decide

-- SKILL.md Wakeup #3 ("Second reviewer"):
-- "Keep one reviewer; add `reviewer-2` while more than 10 issue workers are busy."
-- Note: killed names cannot be reused (Start #4), leaving undecided whether `reviewer-2` is kept
-- or killed (forcing `reviewer-3`, ...) when busy workers fall back to ≤ 10.
inductive SecondReviewerDropPolicy where
  | keepOnceAdded
  | killWhenAtMostTen
  deriving DecidableEq, Repr

-- SKILL.md Wakeup #3 ("Second reviewer"):
-- "Keep one reviewer; add `reviewer-2` while more than 10 issue workers are busy."
def targetReviewerCount
    (dropPolicy : SecondReviewerDropPolicy) -- GAP: GAP-S3
    (currentReviewers : Nat)
    (busyIssueWorkers : Nat) : Nat :=
  if busyIssueWorkers > SkillLimits.secondReviewerBusyThreshold then
    2
  else
    match dropPolicy with
    | .keepOnceAdded     => max 1 currentReviewers
    | .killWhenAtMostTen => 1

-- scripts/ux_sweep.py lines 244 & 253:
-- `n = max(1, min(AGENTS if seeds else AFTER_SEEDS, len(groups), left))`
-- `cap = max(1, left // n)`
def uxSweepAgentCount (seedsOpen groupCount leftInHour : Nat) : Nat :=
  max 1 (min (if seedsOpen > 0 then UxSweepLimits.agents else UxSweepLimits.afterSeeds)
    (min groupCount leftInHour))

-- scripts/ux_sweep.py line 22 & 253:
-- "At most `per_hour` (15) new ux-found issues per hour across all agents." (`cap = max(1, left // n)`)
def uxSweepPerAgentIssueCap (leftInHour agentCount : Nat) : Nat :=
  max 1 (leftInHour / agentCount)

-- Limits consistency theorem: whenever a sweep runs (`groupCount ≥ 1` and `leftInHour ≥ 1`),
-- `ux_sweep.py`'s agent count `n` and per-agent issue cap `cap` never exceed the remaining
-- hourly `ux-found` budget `leftInHour` (`n * cap ≤ leftInHour`).
theorem ux_sweep_respects_hourly_issue_budget
    (seedsOpen groupCount leftInHour : Nat)
    (hLeft : leftInHour ≥ 1) :
    let n := uxSweepAgentCount seedsOpen groupCount leftInHour
    let cap := uxSweepPerAgentIssueCap leftInHour n
    1 ≤ n ∧ n ≤ leftInHour ∧ n * cap ≤ leftInHour := by
  dsimp only
  have hRolePos : 1 ≤ (if seedsOpen > 0 then UxSweepLimits.agents else UxSweepLimits.afterSeeds) := by
    split <;> decide
  have hnPos : 1 ≤ uxSweepAgentCount seedsOpen groupCount leftInHour := by
    unfold uxSweepAgentCount; omega
  have hnLeLeft : uxSweepAgentCount seedsOpen groupCount leftInHour ≤ leftInHour := by
    unfold uxSweepAgentCount; omega
  refine ⟨hnPos, hnLeLeft, ?_⟩
  unfold uxSweepPerAgentIssueCap
  have hDivPos : 1 ≤ leftInHour / uxSweepAgentCount seedsOpen groupCount leftInHour :=
    Nat.div_pos hnLeLeft hnPos
  have hMaxEq :
      max 1 (leftInHour / uxSweepAgentCount seedsOpen groupCount leftInHour) =
      leftInHour / uxSweepAgentCount seedsOpen groupCount leftInHour := by
    omega
  rw [hMaxEq]
  exact Nat.mul_div_le leftInHour _

-- SKILL.md Limits (Ceiling):
-- "At most 30 agents alive in all, sweep agents included; keep the swarm to about 20 while a sweep runs."
def totalAgentsAlive
    (countCoordinator : Bool) -- GAP: GAP-S3
    (issueWorkers reviewers sweepAgents specCheckAgents : Nat) : Nat :=
  (if countCoordinator then 1 else 0) + issueWorkers + reviewers + sweepAgents + specCheckAgents

-- GAP-S3 witness: keeping 20 busy issue workers ("about 20") requires 2 reviewers (`20 > 10` per
-- Wakeup #3); starting a default sweep while seed issues remain (`uxSweepAgentCount 1 10 15 = 10`)
-- produces 32 alive agents (33 counting coordinator), exceeding the 30-agent ceiling!
theorem twenty_busy_workers_with_seed_sweep_exceeds_30_ceiling :
    let busyWorkers := SkillLimits.nominalSweepSwarmTarget
    let revs := targetReviewerCount .killWhenAtMostTen 1 busyWorkers
    let sweepN := uxSweepAgentCount 1 10 UxSweepLimits.perHour
    revs = 2 ∧
    sweepN = 10 ∧
    totalAgentsAlive false busyWorkers revs sweepN 0 = 32 ∧
    totalAgentsAlive true busyWorkers revs sweepN 0 = 33 ∧
    totalAgentsAlive false busyWorkers revs sweepN 0 > SkillLimits.teamCeiling := by
  decide

-- Corrected ceiling theorem (GAP-S3): the 30-agent cap holds during a sweep when the issue worker
-- count satisfies the explicit bound `issueWorkers ≤ 30 - coord - reviewers - sweepAgents - specCheck`.
theorem team_within_ceiling_given_explicit_worker_bound
    (countCoord : Bool) (issueWorkers reviewers sweepAgents specCheckAgents : Nat)
    (hBound : (if countCoord then 1 else 0) + issueWorkers + reviewers + sweepAgents + specCheckAgents
      ≤ SkillLimits.teamCeiling) :
    totalAgentsAlive countCoord issueWorkers reviewers sweepAgents specCheckAgents
      ≤ SkillLimits.teamCeiling :=
  hBound

-- ============================================================================
-- 6. Empty-Backlog Sweep Cadence and Wakeup Progress
--    (SKILL.md intro, Wakeup #1 & #5, Limits, What not to do; scripts/ux_sweep.py; health.py)
-- ============================================================================

-- scripts/ux_sweep.py lines 43-46 & 202-206: each parallel agent has timeout `SECONDS + 60 = 1560` s.
def uxSweepMaxRuntimeS : Nat :=
  UxSweepLimits.minutes * 60 + UxSweepLimits.timeoutGraceS

-- scripts/ux_sweep.py lines 233-239:
def uxSweepSkipped (readyCount : Nat) (elapsedSinceLastStartS : Nat) (leftInHour : Nat) : Bool :=
  if readyCount == 0 && decide (elapsedSinceLastStartS < UxSweepLimits.emptyGapMinutes * 60) then
    true
  else if readyCount != 0 && decide (elapsedSinceLastStartS < UxSweepLimits.gapMinutes * 60) then
    true
  else
    decide (leftInHour ≤ 0)

-- SKILL.md line 31-32: "Brief, add and kill workers, end the turn. The board and the end of a sweep wake you."
-- SKILL.md contains no `schedule` timer step; reviewers sit asleep until @mentioned.
def coordinatorHasWakeupSource
    (hasScheduledTimer : Bool) -- GAP: GAP-S4
    (aliveIssueWorkers : Nat)
    (runningWorkflows : Nat) : Bool :=
  hasScheduledTimer || decide (aliveIssueWorkers > 0) || decide (runningWorkflows > 0)

-- GAP-S4 witness 1: every UX sweep finishes within at most 26 min (1560 s), which is strictly less
-- than `empty_gap_minutes` (30 min = 1800 s), so when `readyCount = 0` an immediate relaunch upon
-- sweep completion is ALWAYS skipped!
theorem empty_backlog_sweep_always_finishes_before_30_min_gap
    (runtimeS leftInHour : Nat)
    (hRun : runtimeS ≤ uxSweepMaxRuntimeS) :
    uxSweepMaxRuntimeS < UxSweepLimits.emptyGapMinutes * 60 ∧
    uxSweepSkipped 0 runtimeS leftInHour = true := by
  have hCap : uxSweepMaxRuntimeS < UxSweepLimits.emptyGapMinutes * 60 := by decide
  have hLt : runtimeS < UxSweepLimits.emptyGapMinutes * 60 := Nat.lt_of_le_of_lt hRun hCap
  refine ⟨hCap, ?_⟩
  simp [uxSweepSkipped, hLt]

-- GAP-S4 witness 2 & corrected progress theorem: when the backlog is empty (`aliveIssueWorkers = 0`
-- because `[idle]` workers were killed) and the sweep just ended (`runningWorkflows = 0` after any
-- immediate relaunch returned `skipped`), the coordinator has a wakeup source to keep sweeping
-- (as required by SKILL.md "Do not stop when the backlog is empty: keep sweeping") IF AND ONLY IF
-- an explicit timer (`hasScheduledTimer = true`) is scheduled.
theorem empty_backlog_progress_iff_scheduled_timer (hasScheduledTimer : Bool) :
    coordinatorHasWakeupSource hasScheduledTimer 0 0 = hasScheduledTimer := by
  cases hasScheduledTimer <;> rfl

-- SKILL.md Wakeup #4 ("Spec check"):
-- "Tell the user on the board, naming the PR and the issues; do not merge the PR yourself
-- (the owner reviews what the theorems claim)."
inductive SpecCheckFollowUp where
  | publishPrAndIssuesAwaitOwner
  | reportGateFailureToUser
  deriving DecidableEq, Repr

-- SKILL.md Wakeup #4 ("Spec check"):
-- "When a spec check ends with `\"passed\": true`, run `python3 .../spec_publish.py '<its output>'` ...
-- do not merge the PR yourself (the owner reviews what the theorems claim). When it ends with
-- `\"passed\": false`, post its `gate` output to the user."
def decideSpecCheckFollowUp (gatePassed : Bool) : SpecCheckFollowUp :=
  if gatePassed then .publishPrAndIssuesAwaitOwner else .reportGateFailureToUser

theorem decideSpecCheckFollowUp_deterministic (passed : Bool) :
    (passed = true → decideSpecCheckFollowUp passed = .publishPrAndIssuesAwaitOwner) ∧
    (passed = false → decideSpecCheckFollowUp passed = .reportGateFailureToUser) := by
  cases passed <;> simp [decideSpecCheckFollowUp]

end Spec.Swarm
