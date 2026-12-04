// brief.json, ARCHITECTURE section 5. Only fields in the contract; nothing fixture-only.
import type { Label, Status } from './labels';

export type Mode = 'live' | 'replay' | 'study';
export type Speaker = 'agent' | 'checker' | 'second opinion';
export type Progress = 'pending' | 'done' | 'running' | 'failed' | 'skipped';

export interface Part { id: string; start: number; end: number; text: string; status: Status; status_rule: string; item_ids: string[] }

export interface Item {
  id: string;
  speaker: Speaker;
  model?: string;
  label: Label;
  label_rule: string;
  headline: string;
  consequence?: { text: string; model: string } | null;
  claim?: { text: string; start: number; end: number } | null;
  requirement_ids: string[];
  evidence_ids: string[];
  group?: string | null;
  looked_for: string;
  found: string;
  auto_explain?: { before: string; after: string; words: string } | null;
  judgement?: { text: string; model: string; request_span: { start: number; end: number }; needs_confirmation: boolean } | null;
}

export interface Brief {
  schema_version: number;
  run_id: string;
  mode: Mode;
  request: { text: string; parts: Part[] };
  summary: { counts: Record<Label, number>; needs_you: string[] };
  checked_line: { checked: string[]; not_checked: string[] };
  items: Item[];
  second_opinion?: {
    model: string; family: string; same_family_as_agent: boolean;
    examined: string[]; not_examined: string[]; item_ids: string[];
    state: Progress; note?: string;
  } | null;
  agent: { model: string; final_message: string; question?: { text: string } | null };
  decide: { accept: { words: string }; send_back: { words: string }; revert: { words: string; files: string[] } };
  evidence: Record<string, Ev>;
  progress: Partial<Record<'evidence' | 'parts' | 'links' | 'words' | 'second_opinion', Progress>>;
}

// Evidence records keyed by ID (ARCHITECTURE section 3). The ID prefix says what it is.
export interface Ev {
  // file F3
  path?: string; status?: string; is_test?: boolean; added?: number; removed?: number;
  // hunk F3.H1
  old_start?: number; old_lines?: number; new_start?: number; new_lines?: number; text?: string;
  // transcript step X12
  n?: number; kind?: string; words?: string; command?: string; exit_code?: number; files?: string[]; url?: string; is_error?: boolean;
  tests?: { passed?: number; failed?: number }; // a test run's counts, when the step ran tests
  // tests P7 / N2
  nodeid?: string; on_base?: string; on_final_code?: string; on_base_code?: string; verdict?: string;
  // test change C1
  before?: string; after?: string; original_on_final_code?: string;
  // mutant M4
  line?: number; operator?: string; killed_by?: string[];
  // uncovered U1
  start?: number; end?: number;
  // check K2
  evidence?: string[];
  // reproducer Z1: a test the second opinion wrote, run on the final code
  test_source?: string; outcome?: 'passed' | 'failed' | 'error'; failure?: string;
}

export interface WhyAnswer { answer: string; cites: string[]; case_against: string }
export type WhyFile = Record<string, Partial<Record<'why' | 'how', WhyAnswer>>>;

export interface RunIndex { runs: { id: string; fixture?: boolean; ended?: string; follow_up_of?: string }[] }

export interface Decision {
  action: 'accept' | 'send_back' | 'revert';
  item_ids: string[];
  message: string;
  reason: string;
  answer: string;
  set_aside?: Record<string, string>; // contradicted or other items the user dismissed or marked wrong, with the reason
}

export type BriefEvent = { type: string; item_id?: string; [k: string]: unknown };
