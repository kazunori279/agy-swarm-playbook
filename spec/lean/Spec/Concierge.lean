namespace Spec.Concierge

/-!
# Live AI Concierge Specification Model

Formalizes the stateful, transitional, and decision requirements in
`examples/02-live-ai-concierge/template/spec/REQUIREMENTS.md` and `ACCEPTANCE.md`
within the scope of `examples/02-live-ai-concierge/template/.agents/swarm/spec_check.md`.
-/

-- R-SET-1: "Language of the UI chrome (English or Japanese). This does not change the language
-- the model answers in."
-- R-LANG-1: "English and Japanese are required; English is the fallback for anything else."
inductive UILang where
  | en
  | ja
  deriving DecidableEq, Repr

def toLowerChars (s : String) : List Char :=
  s.toList.map Char.toLower

def toLowerStr (s : String) : String :=
  String.ofList (toLowerChars s)

-- R-LANG-1: "Every tool takes a BCP-47 `lang`, and the agent passes the language of the turn.
-- Words a card writes itself (for example \"Today\", \"Tomorrow\", \"Feels like\", travel modes,
-- the progress note) are shown in that language. English and Japanese are required; English is
-- the fallback for anything else."
def resolveUILang (bcp47 : String) : UILang :=
  let lower := toLowerChars bcp47
  if lower == ['j', 'a'] || ['j', 'a', '-'].isPrefixOf lower then .ja else .en

theorem resolveUILang_ja :
    resolveUILang "ja" = .ja ∧ resolveUILang "ja-JP" = .ja := by
  decide

theorem resolveUILang_fallback_en :
    resolveUILang "en" = .en ∧ resolveUILang "fr-FR" = .en := by
  decide

-- R-CONV-5: "The status pill shows one of these states, each with a distinct color:
-- - `connecting`
-- - `ready`
-- - `listening` (mic on)
-- - `thinking` (waiting for the model or a tool)
-- - `speaking` (assistant audio playing)
-- - `error` (connection lost; the app reconnects automatically with backoff)"
inductive StatusState where
  | connecting
  | ready
  | listening
  | thinking
  | speaking
  | error
  deriving DecidableEq, Repr

def allStatusStates : List StatusState :=
  [.connecting, .ready, .listening, .thinking, .speaking, .error]

-- REQUIREMENTS.md §12 (`status` row):
-- "`status` | Status pill; also set `data-state` to the R-CONV-5 state name"
def StatusState.dataState : StatusState → String
  | .connecting => "connecting"
  | .ready      => "ready"
  | .listening  => "listening"
  | .thinking   => "thinking"
  | .speaking   => "speaking"
  | .error      => "error"

-- REQUIREMENTS.md §11 (`status` row):
-- "| status | Connecting / Ready / Listening / Thinking / Speaking / Reconnecting
--  | 接続中 / 準備完了 / 聞き取り中 / 考え中 / 話し中 / 再接続中 |"
def StatusState.label : UILang → StatusState → String
  | .en, .connecting => "Connecting"
  | .en, .ready      => "Ready"
  | .en, .listening  => "Listening"
  | .en, .thinking   => "Thinking"
  | .en, .speaking   => "Speaking"
  | .en, .error      => "Reconnecting"
  | .ja, .connecting => "接続中"
  | .ja, .ready      => "準備完了"
  | .ja, .listening  => "聞き取り中"
  | .ja, .thinking   => "考え中"
  | .ja, .speaking   => "話し中"
  | .ja, .error      => "再接続中"

theorem allStatusStates_complete (s : StatusState) :
    s ∈ allStatusStates := by
  cases s <;> decide

theorem status_section11_and_12_agree :
    allStatusStates.length = 6 ∧
    (allStatusStates.map StatusState.dataState).Nodup ∧
    (allStatusStates.map (StatusState.label .en)).Nodup ∧
    (allStatusStates.map (StatusState.label .ja)).Nodup := by
  decide

-- ACCEPTANCE.md A-14: "Switching the language to Japanese changes the status text to Japanese."
theorem status_language_switch_changes_all_labels :
    ∀ s ∈ allStatusStates, s.label .ja ≠ s.label .en := by
  decide

-- R-CONV-5 & R-NF-2:
-- R-CONV-5 defines `listening` (mic on), `thinking` (waiting for the model or a tool),
-- `speaking` (assistant audio playing), and `error` (connection lost).
-- R-NF-2: "The voice path must never block on a tool. While a slow tool runs, the user can keep
-- talking or typing."
structure StatusFlags where
  connecting : Bool
  connectionLost : Bool
  micOn : Bool
  waitingModelOrTool : Bool
  audioPlaying : Bool
  deriving DecidableEq, Repr

-- R-CONV-5: raw condition attached to each non-ready status state.
def statusFlagActive (f : StatusFlags) : StatusState → Bool
  | .connecting => f.connecting
  | .error      => f.connectionLost
  | .listening  => f.micOn
  | .thinking   => f.waitingModelOrTool
  | .speaking   => f.audioPlaying
  | .ready      =>
      !f.connecting && !f.connectionLost && !f.micOn && !f.waitingModelOrTool && !f.audioPlaying

-- R-CONV-5 does not order `connecting`, `error`, `speaking`, `thinking`, and `listening` when two
-- or more hold at once (for instance `micOn` during a slow tool call per R-NF-2, or `micOn` while
-- assistant audio plays).
abbrev StatusPrecedence := List StatusState -- GAP: GAP-C1

-- R-CONV-5: pick the single status pill state using an explicit precedence order over active flags.
def decideStatus
    (prec : StatusPrecedence) -- GAP: GAP-C1
    (f : StatusFlags) : StatusState :=
  match prec.find? (statusFlagActive f) with
  | some s => s
  | none   => .ready

theorem decideStatus_unique (prec : StatusPrecedence) (f : StatusFlags) :
    ∃ s : StatusState, decideStatus prec f = s ∧
      ∀ s', decideStatus prec f = s' → s' = s := by
  refine ⟨decideStatus prec f, rfl, ?_⟩
  intro s' h
  exact h.symm

def precSpeakingFirst : StatusPrecedence :=
  [.error, .connecting, .speaking, .thinking, .listening, .ready]

def precListeningFirst : StatusPrecedence :=
  [.error, .connecting, .listening, .thinking, .speaking, .ready]

def overlappingVoiceAndToolFlags : StatusFlags :=
  { connecting := false
    connectionLost := false
    micOn := true
    waitingModelOrTool := true
    audioPlaying := false }

-- GAP-C1 witness: when mic is on while a tool runs (explicitly allowed by R-NF-2), both
-- `listening` and `thinking` conditions hold and R-CONV-5 does not choose between them.
theorem status_ambiguous_when_mic_and_tool_overlap :
    statusFlagActive overlappingVoiceAndToolFlags .listening = true ∧
    statusFlagActive overlappingVoiceAndToolFlags .thinking = true ∧
    decideStatus precSpeakingFirst overlappingVoiceAndToolFlags = .thinking ∧
    decideStatus precListeningFirst overlappingVoiceAndToolFlags = .listening := by
  decide

-- ACCEPTANCE.md A-06: "During an `audio` event, `status` is `speaking`. After `turn_complete`,
-- it returns to `ready`."
-- Holds when the missing assumption (`micOn = false` and no other active flag) is made explicit.
theorem status_audio_then_ready_when_mic_off
    (fAudio fDone : StatusFlags)
    (hAudio : fAudio = { connecting := false, connectionLost := false, micOn := false,
                         waitingModelOrTool := false, audioPlaying := true })
    (hDone : fDone = { connecting := false, connectionLost := false, micOn := false,
                       waitingModelOrTool := false, audioPlaying := false }) :
    decideStatus precSpeakingFirst fAudio = .speaking ∧
    decideStatus precSpeakingFirst fDone = .ready ∧
    decideStatus precListeningFirst fAudio = .speaking ∧
    decideStatus precListeningFirst fDone = .ready := by
  subst hAudio; subst hDone; decide

-- GAP-C1 witness for A-06 vs R-CONV-5: if `micOn = true` when `turn_complete` ends playback,
-- R-CONV-5's `listening` ("mic on") disagrees with A-06 ("After `turn_complete`, it returns to `ready`").
theorem status_after_turn_complete_with_mic_on_is_listening_not_ready :
    let fMicIdle : StatusFlags :=
      { connecting := false, connectionLost := false, micOn := true,
        waitingModelOrTool := false, audioPlaying := false }
    decideStatus precSpeakingFirst fMicIdle = .listening ∧
    decideStatus precSpeakingFirst fMicIdle ≠ .ready := by
  decide

-- REQUIREMENTS.md §4 ("Tools and cards"):
-- `weather`, `web_search`, `maps_search`, `maps_route`, `place_info`, `image_search`,
-- `youtube_search`, `remember`.
inductive ToolName where
  | weather
  | web_search
  | maps_search
  | maps_route
  | place_info
  | image_search
  | youtube_search
  | remember
  deriving DecidableEq, Repr

def allTools : List ToolName :=
  [.weather, .web_search, .maps_search, .maps_route,
   .place_info, .image_search, .youtube_search, .remember]

-- REQUIREMENTS.md §4 table:
-- "| `remember(topic, fact)` | No card; see R-MEM |" (all other 7 tools map to a card).
def ToolName.producesCard : ToolName → Bool
  | .remember => false
  | _         => true

-- REQUIREMENTS.md §11 (`progress` row) & R-CONV-6:
-- "| progress | Checking the weather… / Searching the web… / Searching maps… / Finding a route… /
--  Looking up the place… / Searching images… / Searching videos… | 天気を確認しています… /
--  ウェブを検索しています… / 地図を検索しています… / ルートを検索しています… /
--  場所を調べています… / 画像を検索しています… / 動画を検索しています… |"
def section11Progress (lang : UILang) : ToolName → Option String
  | .weather        => some (match lang with | .en => "Checking the weather…" | .ja => "天気を確認しています…")
  | .web_search     => some (match lang with | .en => "Searching the web…"    | .ja => "ウェブを検索しています…")
  | .maps_search    => some (match lang with | .en => "Searching maps…"       | .ja => "地図を検索しています…")
  | .maps_route     => some (match lang with | .en => "Finding a route…"      | .ja => "ルートを検索しています…")
  | .place_info     => some (match lang with | .en => "Looking up the place…" | .ja => "場所を調べています…")
  | .image_search   => some (match lang with | .en => "Searching images…"     | .ja => "画像を検索しています…")
  | .youtube_search => some (match lang with | .en => "Searching videos…"     | .ja => "動画を検索しています…")
  | .remember       => none

-- R-CONV-6 & R-SCRIPT-2:
-- R-CONV-6: "While a tool is running, the feed shows a small progress note naming the tool, for
-- example \"Checking the weather…\". It is removed or replaced when the card arrives."
-- R-SCRIPT-2: "`tool_call` runs the same UI path as a live tool call: progress note (R-CONV-6),
-- then a card rendered from `result`. The real tool is not executed. `remember` calls are applied
-- to the memory store."
def toolProgressNote
    (rememberProgress : UILang → Option String) -- GAP: GAP-C2
    (lang : UILang) (t : ToolName) : Option String :=
  match section11Progress lang t with
  | some note => some note
  | none      => rememberProgress lang

theorem card_tools_match_section11_progress :
    ∀ t ∈ allTools, ∀ lang ∈ ([.en, .ja] : List UILang),
      (section11Progress lang t).isSome = t.producesCard := by
  decide

-- GAP-C2 witness: `remember` is a §4 tool and scripted `tool_call` (A-26), yet §11 defines no
-- progress text for it and §4 says it produces no card (so R-CONV-6's "when the card arrives"
-- removal trigger never occurs).
theorem remember_lacks_card_and_section11_progress :
    ToolName.remember.producesCard = false ∧
    section11Progress .en .remember = none ∧
    section11Progress .ja .remember = none := by
  decide

-- R-SET-3: "Voice: one of `Kore`, `Puck`, `Charon`, `Aoede`, `Fenrir`. The server provides the
-- list and the default through an endpoint, so the list is not hard-coded in two places."
-- ACCEPTANCE.md A-14: "`setting-voice` offers exactly the server's five voices."
inductive Voice where
  | Kore
  | Puck
  | Charon
  | Aoede
  | Fenrir
  deriving DecidableEq, Repr

-- R-SET-3: "Voice: one of `Kore`, `Puck`, `Charon`, `Aoede`, `Fenrir`. The server provides the
-- list and the default through an endpoint, so the list is not hard-coded in two places."
def serverVoices : List Voice :=
  [.Kore, .Puck, .Charon, .Aoede, .Fenrir]

theorem serverVoices_five_distinct :
    serverVoices.length = 5 ∧ serverVoices.Nodup := by
  decide

-- R-SCRIPT-1: "For each user message, typed or chip, the server picks the first turn whose `match`
-- occurs in the message as a case-insensitive substring. If none matches, it uses `fallback`.
-- It then replays the events in order. Any event may carry `\"delay_ms\"` (default 100), which is
-- a wait before the event takes effect. For `tool_call`, the progress note appears as soon as the
-- event starts and the card appears after `delay_ms`, which is how a slow tool is simulated."
def defaultEventDelayMs : Nat := 100

def isSublist {α : Type} [DecidableEq α] (needle haystack : List α) : Bool :=
  let rec go : List α → Bool
    | [] => needle.isEmpty
    | h :: t => needle.isPrefixOf (h :: t) || go t
  needle.isEmpty || go haystack

-- R-SCRIPT-1: "For each user message, typed or chip, the server picks the first turn whose `match`
-- occurs in the message as a case-insensitive substring."
def containsSubstrCI (message pattern : String) : Bool :=
  isSublist (toLowerChars pattern) (toLowerChars message)

-- R-SCRIPT-2: "Event semantics:
-- - `transcript` appends text to the current assistant bubble, exactly like a live output transcription.
-- - `tool_call` runs the same UI path as a live tool call: progress note (R-CONV-6), then a card
--   rendered from `result`. The real tool is not executed. `remember` calls are applied to the memory store.
-- - `audio` makes the server send `ms` milliseconds of 24 kHz PCM (a quiet tone is fine) through
--   the real playback path, so the status shows `speaking` while it plays.
-- - `turn_complete` ends the turn."
inductive ScriptEvent where
  | transcript (text : String) (delayMs : Nat := defaultEventDelayMs)
  | toolCall (tool : ToolName) (rememberFact : Option (String × String)) (delayMs : Nat := defaultEventDelayMs)
  | audio (ms : Nat) (delayMs : Nat := defaultEventDelayMs)
  | turnComplete (delayMs : Nat := defaultEventDelayMs)
  deriving DecidableEq, Repr

structure ScriptTurn where
  matchPattern : String
  events : List ScriptEvent
  deriving DecidableEq, Repr

structure ConciergeScript where
  turns : List ScriptTurn
  fallback : List ScriptEvent
  deriving DecidableEq, Repr

-- R-SCRIPT-1: "For each user message, typed or chip, the server picks the first turn whose `match`
-- occurs in the message as a case-insensitive substring. If none matches, it uses `fallback`."
def selectScriptEvents (script : ConciergeScript) (userMessage : String) : List ScriptEvent :=
  match script.turns.find? (fun t => containsSubstrCI userMessage t.matchPattern) with
  | some t => t.events
  | none   => script.fallback

theorem selectScriptEvents_unique (script : ConciergeScript) (msg : String) :
    ∃ evs : List ScriptEvent, selectScriptEvents script msg = evs ∧
      ∀ evs', selectScriptEvents script msg = evs' → evs' = evs := by
  refine ⟨selectScriptEvents script msg, rfl, ?_⟩
  intro evs' h
  exact h.symm

theorem selectScriptEvents_first_match_wins :
    let t1 : ScriptTurn := { matchPattern := "kyoto", events := [.transcript "first" 100, .turnComplete 100] }
    let t2 : ScriptTurn := { matchPattern := "weather in kyoto", events := [.transcript "second" 100, .turnComplete 100] }
    let s : ConciergeScript := { turns := [t1, t2], fallback := [.turnComplete 100] }
    selectScriptEvents s "What is the WEATHER IN KYOTO?" = t1.events := by
  decide

theorem selectScriptEvents_fallback_when_unmatched (s : ConciergeScript) (msg : String)
    (hNone : s.turns.find? (fun t => containsSubstrCI msg t.matchPattern) = none) :
    selectScriptEvents s msg = s.fallback := by
  simp [selectScriptEvents, hNone]

-- R-SCRIPT-2 & A-05:
-- R-SCRIPT-2: "`transcript` appends text to the current assistant bubble, exactly like a live output transcription."
-- A-05: "After a scripted turn, a single `msg-assistant` holds all of that turn's `transcript` texts, in order."
-- Neither specifies whether consecutive `transcript` texts are joined directly or with a space.
inductive TranscriptJoinPolicy where
  | rawConcat
  | spaceSeparated
  deriving DecidableEq, Repr

-- R-SCRIPT-2 & A-05:
-- "`transcript` appends text to the current assistant bubble, exactly like a live output transcription."
-- "After a scripted turn, a single `msg-assistant` holds all of that turn's `transcript` texts, in order."
def appendTranscript
    (joinPolicy : TranscriptJoinPolicy) -- GAP: GAP-C4
    (current chunk : String) : String :=
  match joinPolicy with
  | .rawConcat => current ++ chunk
  | .spaceSeparated => if current.isEmpty then chunk else current ++ " " ++ chunk

-- GAP-C4 witness on REQUIREMENTS.md §9's sample turn:
-- `"Let me check the weather in Kyoto."` followed by `"It is 20 degrees and clear in Kyoto."`
-- lacks any separator space under `rawConcat`, while `spaceSeparated` splits sub-word streaming chunks.
theorem sample_script_transcript_join_tradeoff :
    let e1 := "Let me check the weather in Kyoto."
    let e2 := "It is 20 degrees and clear in Kyoto."
    appendTranscript .rawConcat e1 e2 =
      "Let me check the weather in Kyoto.It is 20 degrees and clear in Kyoto." ∧
    appendTranscript .spaceSeparated "Hel" "lo" = "Hel lo" := by
  decide

-- R-SCRIPT-1, R-SCRIPT-2, A-06, A-13:
-- R-SCRIPT-1 specifies `delay_ms` ("a wait before the event takes effect") and `tool_call`'s card
-- wait, but does not state whether an `audio` event blocks subsequent events in the turn for `ms`.
def eventReplayStepMs
    (audioBlocksNextEvents : Bool) -- GAP: GAP-C4
    : ScriptEvent → Nat
  | .transcript _ d   => d
  | .toolCall _ _ d   => d
  | .audio ms d       => if audioBlocksNextEvents then d + ms else d
  | .turnComplete d   => d

-- GAP-C4 witness: if `audio` does not block subsequent events for `ms`, a 5000 ms `audio` event
-- followed by a `transcript` and `turn_complete` (default 100 ms delays) finishes replay in 300 ms
-- (< 1000 ms in A-13), before a barge-in during the 5000 ms audio playback can suppress the trailing transcript.
theorem nonblocking_audio_finishes_turn_before_playback_ends :
    let evs : List ScriptEvent := [.audio 5000 100, .transcript "trailing" 100, .turnComplete 100]
    let totalNoBlock := (evs.map (eventReplayStepMs false)).foldl (· + ·) 0
    let totalBlock := (evs.map (eventReplayStepMs true)).foldl (· + ·) 0
    totalNoBlock = 300 ∧ totalBlock = 5300 ∧ totalNoBlock < 5000 := by
  decide

-- R-SET-5: "Interruption: the \"Allow barge-in while speaking\" checkbox (R-CONV-4). It is on by default."
def defaultAllowBargeIn : Bool := true

-- R-CONV-4 & R-SCRIPT-3:
-- R-CONV-4: "When \"Allow barge-in while speaking\" is on in settings, and the user starts speaking
-- or sends a message while the assistant is speaking, playback stops at once. The assistant bubble
-- keeps the text spoken so far, and the new turn proceeds. When the setting is off, the assistant
-- finishes speaking first."
-- R-SCRIPT-3: "Barge-in applies to replay. A new user message during replay cancels the rest of
-- the current turn when barge-in is allowed, and is queued until the turn ends when it is not."
inductive ReplayPhase where
  | idle
  | thinkingTool
  | speakingAudio
  | waitingNextEvent
  deriving DecidableEq, Repr

inductive BargeInScope where
  | onlyWhileSpeaking -- R-CONV-4 literal wording ("while the assistant is speaking")
  | anyActiveReplay   -- R-SCRIPT-3 literal wording ("during replay")
  deriving DecidableEq, Repr

structure ReplayState where
  phase : ReplayPhase
  assistantBubble : String
  remainingEvents : List ScriptEvent
  progressNoteVisible : Bool
  queuedUserMessages : List String
  deriving DecidableEq, Repr

-- R-CONV-4 & R-SCRIPT-3:
-- "When \"Allow barge-in while speaking\" is on in settings, and the user starts speaking or sends
-- a message while the assistant is speaking, playback stops at once."
-- "A new user message during replay cancels the rest of the current turn when barge-in is allowed,
-- and is queued until the turn ends when it is not."
def shouldCancelOnUserMessage
    (allowBargeIn : Bool)
    (scope : BargeInScope) -- GAP: GAP-C3
    (phase : ReplayPhase) : Bool :=
  allowBargeIn &&
    match scope with
    | .onlyWhileSpeaking => phase == .speakingAudio
    | .anyActiveReplay   => phase != .idle

-- R-CONV-4 & R-SCRIPT-3:
-- "The assistant bubble keeps the text spoken so far, and the new turn proceeds. When the setting
-- is off, the assistant finishes speaking first."
-- "A new user message during replay cancels the rest of the current turn when barge-in is allowed,
-- and is queued until the turn ends when it is not."
def handleUserMessageDuringReplay
    (allowBargeIn : Bool)
    (scope : BargeInScope) -- GAP: GAP-C3
    (clearProgressOnCancel : Bool) -- GAP: GAP-C2
    (st : ReplayState)
    (newUserMsg : String)
    (newTurnEvents : List ScriptEvent) : ReplayState :=
  if st.phase == .idle then
    { phase := .waitingNextEvent
      assistantBubble := ""
      remainingEvents := newTurnEvents
      progressNoteVisible := false
      queuedUserMessages := st.queuedUserMessages }
  else if shouldCancelOnUserMessage allowBargeIn scope st.phase then
    { phase := .waitingNextEvent
      assistantBubble := st.assistantBubble
      remainingEvents := newTurnEvents
      progressNoteVisible := if clearProgressOnCancel then false else st.progressNoteVisible
      queuedUserMessages := st.queuedUserMessages }
  else
    { st with queuedUserMessages := st.queuedUserMessages ++ [newUserMsg] }

-- ACCEPTANCE.md A-13 (barge-in on while speaking): under either scope, sending a message during
-- `speakingAudio` cancels `st.remainingEvents` (so trailing transcripts of the first turn are dropped)
-- and keeps `st.assistantBubble` emitted so far.
theorem barge_in_on_while_speaking_cancels_remaining
    (scope : BargeInScope) (clearProg : Bool) (st : ReplayState)
    (msg : String) (nextEvs : List ScriptEvent)
    (hSpeak : st.phase = .speakingAudio) :
    let st' := handleUserMessageDuringReplay true scope clearProg st msg nextEvs
    st'.remainingEvents = nextEvs ∧ st'.assistantBubble = st.assistantBubble := by
  cases scope <;> simp [handleUserMessageDuringReplay, shouldCancelOnUserMessage, hSpeak]

-- ACCEPTANCE.md A-13 (barge-in off): when barge-in is disabled and a turn is active, the current
-- turn's remaining events continue untouched and the new message is queued at the tail.
theorem barge_in_off_queues_message
    (scope : BargeInScope) (clearProg : Bool) (st : ReplayState)
    (msg : String) (nextEvs : List ScriptEvent)
    (hActive : st.phase ≠ .idle) :
    let st' := handleUserMessageDuringReplay false scope clearProg st msg nextEvs
    st'.remainingEvents = st.remainingEvents ∧
    st'.queuedUserMessages = st.queuedUserMessages ++ [msg] := by
  have hIdle : (st.phase == .idle) = false := beq_false_of_ne hActive
  simp [handleUserMessageDuringReplay, shouldCancelOnUserMessage, hIdle]

-- GAP-C3 & GAP-C2 witness: during an in-flight `tool_call` (`phase = .thinkingTool`, progress note
-- visible), R-CONV-4 (`onlyWhileSpeaking`) queues the message whereas R-SCRIPT-3 (`anyActiveReplay`)
-- cancels the turn, and R-CONV-6 does not specify clearing `progressNoteVisible` when no card arrives.
theorem barge_in_during_tool_call_disagrees :
    let st : ReplayState :=
      { phase := .thinkingTool
        assistantBubble := "Checking…"
        remainingEvents := [.transcript "done" 100, .turnComplete 100]
        progressNoteVisible := true
        queuedUserMessages := [] }
    let nextEvs : List ScriptEvent := [.transcript "new answer" 100, .turnComplete 100]
    (handleUserMessageDuringReplay true .onlyWhileSpeaking true st "hi" nextEvs).queuedUserMessages = ["hi"] ∧
    (handleUserMessageDuringReplay true .anyActiveReplay true st "hi" nextEvs).queuedUserMessages = [] ∧
    (handleUserMessageDuringReplay true .anyActiveReplay false st "hi" nextEvs).progressNoteVisible = true := by
  decide

-- R-PROF-1: "`PROFILES=alice,bob` makes a \"Who\" picker appear in settings. Each profile has its
-- own conversations and memory. Switching profiles clears the screen and reconnects; the chosen
-- profile applies to that tab. With zero or one profile the picker is hidden and a single default
-- profile is used."
-- REQUIREMENTS.md §12: "(`setting-profile` exists only with 2 or more profiles)"
def profilePickerVisible (profiles : List String) : Bool :=
  decide (profiles.length ≥ 2)

-- R-PROF-1: "With zero or one profile the picker is hidden and a single default profile is used."
def initialTabProfile
    (profiles : List String)
    (multiProfileInitialIdx : Nat := 0) -- GAP: GAP-C5
    (emptyFallback : String := "default") : String :=
  match profiles with
  | []      => emptyFallback
  | [single] => single
  | _       => profiles.getD multiProfileInitialIdx emptyFallback

theorem profilePicker_visibility_rules :
    profilePickerVisible [] = false ∧
    profilePickerVisible ["alice"] = false ∧
    profilePickerVisible ["alice", "bob"] = true := by
  decide

-- R-MEM-1: "The agent calls `remember(topic, fact)` when the user states a lasting fact or
-- preference. A fact with the same topic (case-insensitive) replaces the old one. Facts belong to
-- the profile, not the tab, and are given to the model in every new conversation of that profile,
-- in any tab."
-- R-MEM-2: "Settings shows a \"What I remember\" list of the current profile's facts (topic: fact).
-- It updates when a fact is added or replaced. Forget my history empties it."
structure FactEntry where
  topic : String
  fact : String
  deriving DecidableEq, Repr

inductive TopicCasePolicy where
  | keepOriginal
  | useLatest
  | normalizeLower
  deriving DecidableEq, Repr

def chooseTopicCase
    (policy : TopicCasePolicy) -- GAP: GAP-C7
    (oldTopic newTopic : String) : String :=
  match policy with
  | .keepOriginal   => oldTopic
  | .useLatest      => newTopic
  | .normalizeLower => toLowerStr newTopic

-- R-MEM-1 & R-MEM-2:
-- "The agent calls `remember(topic, fact)` when the user states a lasting fact or preference.
-- A fact with the same topic (case-insensitive) replaces the old one."
-- "Settings shows a \"What I remember\" list of the current profile's facts (topic: fact).
-- It updates when a fact is added or replaced."
def rememberFact
    (policy : TopicCasePolicy) -- GAP: GAP-C7
    (facts : List FactEntry)
    (topic fact : String) : List FactEntry :=
  let key := toLowerChars topic
  if facts.any (fun e => toLowerChars e.topic == key) then
    facts.map (fun e =>
      if toLowerChars e.topic == key then
        { topic := chooseTopicCase policy e.topic topic, fact := fact }
      else e)
  else
    let storedTopic := match policy with | .normalizeLower => toLowerStr topic | _ => topic
    facts ++ [{ topic := storedTopic, fact := fact }]

-- ACCEPTANCE.md A-26: "A scripted `remember` call adds a `memory-item`. A second call with the
-- same topic in different case replaces it."
theorem remember_replaces_case_insensitively (policy : TopicCasePolicy) :
    let m1 := rememberFact policy [] "diet" "vegetarian"
    let m2 := rememberFact policy m1 "Diet" "vegan"
    m1.length = 1 ∧ m2.length = 1 ∧ (m2.map FactEntry.fact) = ["vegan"] := by
  cases policy <;> decide

theorem rememberFact_preserves_length_on_existing_key
    (policy : TopicCasePolicy) (facts : List FactEntry) (topic fact : String)
    (hExists : (facts.any (fun e => toLowerChars e.topic == toLowerChars topic)) = true) :
    (rememberFact policy facts topic fact).length = facts.length := by
  simp [rememberFact, hExists]

theorem rememberFact_increments_length_on_new_key
    (policy : TopicCasePolicy) (facts : List FactEntry) (topic fact : String)
    (hNew : (facts.any (fun e => toLowerChars e.topic == toLowerChars topic)) = false) :
    (rememberFact policy facts topic fact).length = facts.length + 1 := by
  simp [rememberFact, hNew]

-- GAP-C7 witness: the displayed topic in `What I remember` (`topic: fact`) differs across policies.
theorem remember_displayed_topic_depends_on_case_policy :
    let run (p : TopicCasePolicy) :=
      (rememberFact p (rememberFact p [] "diet" "vegetarian") "Diet" "vegan").map FactEntry.topic
    run .keepOriginal = ["diet"] ∧
    run .useLatest = ["Diet"] ∧
    run .normalizeLower = ["diet"] := by
  decide

-- R-HIST-1 & R-HIST-2:
-- R-HIST-1: "A conversation belongs to one browser tab. The page keeps a random tab id in
-- `sessionStorage` (it survives a reload of that tab; a new tab gets a new one) and sends it with
-- every connection; the server keys conversations by profile and tab id. Reloading a tab within
-- `SESSION_IDLE_GAP_S` (default 1800) of its last activity resumes that tab's conversation: the
-- feed shows its previous turns again and the model remembers them. A new tab starts a new
-- conversation with an empty feed and no recap of another tab's conversation (another tab may be
-- another person). Two tabs open at once never show or receive each other's turns or cards."
-- R-HIST-2: "After a longer gap, that tab's next connection starts a new conversation with an
-- empty feed. A 2–3 sentence recap of that tab's previous conversation is generated and given to
-- the model as context, so a follow-up like \"book it for the same time\" still makes sense.
-- In scripted mode the recap is not generated, but the rollover must still happen."
def defaultSessionIdleGapS : Nat := 1800

structure ConversationKey where
  profile : String
  tabId : String
  deriving DecidableEq, Repr

theorem distinct_tabs_have_disjoint_keys (profile tab1 tab2 : String) (hNe : tab1 ≠ tab2) :
    ({ profile := profile, tabId := tab1 } : ConversationKey) ≠
    { profile := profile, tabId := tab2 } := by
  intro hEq
  cases hEq
  exact hNe rfl

inductive ConnectKind where
  | reload
  | newTab
  | voiceChange   -- R-SET-3: "Changing the voice reconnects the session. The conversation is kept."
  | profileSwitch -- R-PROF-1 & A-25
  deriving DecidableEq, Repr

inductive VoiceReconnectPolicy where
  | alwaysKeepConversation     -- R-SET-3 literal rule
  | subjectToIdleGapRollover   -- R-HIST-2 literal rule ("that tab's next connection")
  deriving DecidableEq, Repr

inductive ProfileSwitchPolicy where
  | leaveScreenCleared         -- R-PROF-1 literal rule ("clears the screen and reconnects")
  | resumeTargetWithinIdleGap  -- A-25 rule ("they come back when switching back to alice")
  deriving DecidableEq, Repr

inductive ConnectOutcome where
  | resumeConversation (visibleFeedTurns : List String)
  | newConversation (recapGivenToModel : Bool)
  deriving DecidableEq, Repr

-- R-HIST-1, R-HIST-2, R-SET-3, R-PROF-1 & A-25:
-- "Reloading a tab within `SESSION_IDLE_GAP_S` (default 1800) of its last activity resumes that
-- tab's conversation ... A new tab starts a new conversation with an empty feed and no recap"
-- "After a longer gap, that tab's next connection starts a new conversation with an empty feed.
-- A 2–3 sentence recap of that tab's previous conversation is generated ... In scripted mode the
-- recap is not generated, but the rollover must still happen."
-- "Changing the voice reconnects the session. The conversation is kept."
-- "Switching profiles clears the screen and reconnects; the chosen profile applies to that tab."
def decideConnection
    (idleGapS : Nat)
    (scriptedMode : Bool)
    (voicePolicy : VoiceReconnectPolicy) -- GAP: GAP-C5
    (switchPolicy : ProfileSwitchPolicy) -- GAP: GAP-C5
    (kind : ConnectKind)
    (previousTurns : Option (List String))
    (elapsedIdleS : Nat) : ConnectOutcome :=
  let resumeOrRollover : ConnectOutcome :=
    match previousTurns with
    | none => .newConversation false
    | some turns =>
        if elapsedIdleS ≤ idleGapS then
          .resumeConversation turns
        else
          .newConversation (!scriptedMode && !turns.isEmpty)
  match kind with
  | .newTab => .newConversation false
  | .reload => resumeOrRollover
  | .voiceChange =>
      match voicePolicy with
      | .alwaysKeepConversation =>
          match previousTurns with
          | some turns => .resumeConversation turns
          | none       => .newConversation false
      | .subjectToIdleGapRollover => resumeOrRollover
  | .profileSwitch =>
      match switchPolicy with
      | .leaveScreenCleared        => .newConversation false
      | .resumeTargetWithinIdleGap => resumeOrRollover

-- R-HIST-1 & A-24: reloading within `SESSION_IDLE_GAP_S` resumes the conversation under all policies.
theorem reload_within_idle_gap_resumes
    (idleGapS : Nat) (scripted : Bool)
    (vp : VoiceReconnectPolicy) (sp : ProfileSwitchPolicy)
    (turns : List String) (elapsedS : Nat)
    (hWithin : elapsedS ≤ idleGapS) :
    decideConnection idleGapS scripted vp sp .reload (some turns) elapsedS =
      .resumeConversation turns := by
  simp [decideConnection, hWithin]

-- R-HIST-2 & A-24: reloading after a longer gap starts a new conversation with an empty feed,
-- generating a recap in live mode and skipping recap generation in scripted mode.
theorem reload_after_idle_gap_rolls_over
    (idleGapS : Nat) (scripted : Bool)
    (vp : VoiceReconnectPolicy) (sp : ProfileSwitchPolicy)
    (t : String) (ts : List String) (elapsedS : Nat)
    (hLonger : ¬ (elapsedS ≤ idleGapS)) :
    decideConnection idleGapS scripted vp sp .reload (some (t :: ts)) elapsedS =
      .newConversation (!scripted) := by
  simp [decideConnection, hLonger]

-- ACCEPTANCE.md A-24 concrete check: "With `SESSION_IDLE_GAP_S=2`, a reload after 3 s of
-- inactivity shows an empty feed."
theorem acceptance_A24_two_second_gap_rollover :
    decideConnection 2 true .alwaysKeepConversation .resumeTargetWithinIdleGap
      .reload (some ["turn-1"]) 3 = .newConversation false := by
  decide

-- R-HIST-1: "A new tab starts a new conversation with an empty feed and no recap of another tab's conversation"
theorem new_tab_always_starts_empty_without_recap
    (idleGapS : Nat) (scripted : Bool)
    (vp : VoiceReconnectPolicy) (sp : ProfileSwitchPolicy)
    (prev : Option (List String)) (elapsedS : Nat) :
    decideConnection idleGapS scripted vp sp .newTab prev elapsedS =
      .newConversation false := by
  rfl

-- GAP-C5 witness 1: changing the voice after > `SESSION_IDLE_GAP_S` of inactivity makes R-SET-3
-- ("Changing the voice reconnects the session. The conversation is kept.") contradict R-HIST-2
-- ("After a longer gap, that tab's next connection starts a new conversation with an empty feed.").
theorem voice_change_after_idle_gap_contradicts_R_SET_3_and_R_HIST_2 :
    decideConnection 1800 false .alwaysKeepConversation .resumeTargetWithinIdleGap
      .voiceChange (some ["turn-1"]) 1801 = .resumeConversation ["turn-1"] ∧
    decideConnection 1800 false .subjectToIdleGapRollover .resumeTargetWithinIdleGap
      .voiceChange (some ["turn-1"]) 1801 = .newConversation true := by
  decide

-- GAP-C5 witness 2: R-PROF-1 ("Switching profiles clears the screen and reconnects") vs A-25
-- ("Turns made as alice are not shown after switching to bob, and they come back when switching back to alice").
theorem profile_switch_back_disagrees_without_resume_rule :
    decideConnection 1800 true .alwaysKeepConversation .leaveScreenCleared
      .profileSwitch (some ["alice-turn"]) 10 = .newConversation false ∧
    decideConnection 1800 true .alwaysKeepConversation .resumeTargetWithinIdleGap
      .profileSwitch (some ["alice-turn"]) 10 = .resumeConversation ["alice-turn"] := by
  decide

-- R-SET-6: "Clear conversation clears the feed and the cards on screen only."
-- R-SET-7: "Forget my history deletes all stored conversations and remembered facts of the current
-- profile (R-HIST, R-MEM) after a confirmation."
structure ProfileTabState where
  screenFeed : List String
  screenCards : List String
  storedTurns : List String
  storedFacts : List FactEntry
  deriving DecidableEq, Repr

-- R-SET-6: "Clear conversation clears the feed and the cards on screen only."
def clearConversation
    (rolloverStoredConversation : Bool) -- GAP: GAP-C6
    (st : ProfileTabState) : ProfileTabState :=
  { st with
    screenFeed := []
    screenCards := []
    storedTurns := if rolloverStoredConversation then [] else st.storedTurns }

-- R-SET-7: "Forget my history deletes all stored conversations and remembered facts of the current
-- profile (R-HIST, R-MEM) after a confirmation."
def forgetMyHistory
    (confirmed : Bool)
    (alsoClearCurrentScreen : Bool) -- GAP: GAP-C6
    (st : ProfileTabState) : ProfileTabState :=
  if !confirmed then
    st
  else
    { screenFeed := if alsoClearCurrentScreen then [] else st.screenFeed
      screenCards := if alsoClearCurrentScreen then [] else st.screenCards
      storedTurns := []
      storedFacts := [] }

-- ACCEPTANCE.md A-16: "`clear-conversation` empties the feed and the cards."
theorem clearConversation_empties_screen (rollover : Bool) (st : ProfileTabState) :
    (clearConversation rollover st).screenFeed = [] ∧
    (clearConversation rollover st).screenCards = [] := by
  simp [clearConversation]

-- GAP-C6 witness: if `Clear conversation` acts "on screen only" (`rollover = false`), reloading
-- within `SESSION_IDLE_GAP_S` (R-HIST-1) restores the cleared bubbles back onto the screen.
theorem clearConversation_screen_only_reappears_on_reload :
    let st : ProfileTabState :=
      { screenFeed := ["hello"], screenCards := ["wx"], storedTurns := ["hello"], storedFacts := [] }
    let cleared := clearConversation false st
    cleared.screenFeed = [] ∧
    decideConnection 1800 true .alwaysKeepConversation .resumeTargetWithinIdleGap
      .reload (some cleared.storedTurns) 5 = .resumeConversation ["hello"] := by
  decide

-- R-SET-7, R-MEM-2, A-26: confirmed `Forget my history` empties stored facts and stored turns
-- (so the next reload shows no previous bubbles), while unconfirmed leaves state intact.
theorem forgetMyHistory_confirmed_clears_storage (clearScreen : Bool) (st : ProfileTabState) :
    (forgetMyHistory true clearScreen st).storedFacts = [] ∧
    (forgetMyHistory true clearScreen st).storedTurns = [] ∧
    forgetMyHistory false clearScreen st = st := by
  simp [forgetMyHistory]

end Spec.Concierge
