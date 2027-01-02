export interface GuestQuizAttemptRecord {
  attemptId: string;
  conceptSlug: string;
  scorePercent: number;
  correctCount: number;
  totalQuestions: number;
  passed: boolean;
  submittedAt: string;
  versionNumber: number;
}

export interface GuestConceptProgressRecord {
  conceptSlug: string;
  theoryCompleted: boolean;
  theoryCompletedAt: string | null;
  bestQuizScore: number | null;
  quizPassed: boolean;
  quizPassedAt: string | null;
  quizVersionNumber: number | null;
  attempts: GuestQuizAttemptRecord[];
  lastActivity: "theory_completed" | "quiz_attempted" | "quiz_passed" | null;
  updatedAt: string;
}

export interface GuestStorageResult<T> {
  ok: boolean;
  storageAvailable: boolean;
  data: T | null;
  error: string | null;
}

const DB_NAME = "dsa-virtual-lab-guest-progress";
const DB_VERSION = 1;
const STORE_NAME = "conceptProgress";
const CHANNEL_NAME = "dsa-virtual-lab-guest-progress";
const MAX_LOCAL_ATTEMPTS_PER_CONCEPT = 50;

function notifyGuestProgressChanged(): void {
  if (typeof window === "undefined" || typeof BroadcastChannel === "undefined") {
    return;
  }
  try {
    const channel = new BroadcastChannel(CHANNEL_NAME);
    channel.postMessage({ type: "guest-progress-updated", timestamp: Date.now() });
    channel.close();
  } catch {
    // Ignore channel errors in restricted environments
  }
}

export function subscribeGuestProgressChanges(onChange: () => void): () => void {
  if (typeof window === "undefined" || typeof BroadcastChannel === "undefined") {
    return () => {};
  }
  try {
    const channel = new BroadcastChannel(CHANNEL_NAME);
    channel.onmessage = () => {
      onChange();
    };
    return () => {
      channel.close();
    };
  } catch {
    return () => {};
  }
}

function getIndexedDbFactory(): IDBFactory | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    return window.indexedDB ?? null;
  } catch {
    return null;
  }
}

function openGuestDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const factory = getIndexedDbFactory();
    if (!factory) {
      reject(new Error("IndexedDB is not available in this browser."));
      return;
    }
    const request = factory.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "conceptSlug" });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () =>
      reject(request.error ?? new Error("Unable to open guest IndexedDB storage."));
  });
}

function createEmptyRecord(conceptSlug: string, nowIso: string): GuestConceptProgressRecord {
  return {
    conceptSlug,
    theoryCompleted: false,
    theoryCompletedAt: null,
    bestQuizScore: null,
    quizPassed: false,
    quizPassedAt: null,
    quizVersionNumber: null,
    attempts: [],
    lastActivity: null,
    updatedAt: nowIso,
  };
}

export async function listGuestProgress(): Promise<
  GuestStorageResult<Record<string, GuestConceptProgressRecord>>
> {
  let db: IDBDatabase | null = null;
  try {
    db = await openGuestDatabase();
    const records = await new Promise<GuestConceptProgressRecord[]>((resolve, reject) => {
      const tx = db!.transaction(STORE_NAME, "readonly");
      const store = tx.objectStore(STORE_NAME);
      const req = store.getAll();
      req.onsuccess = () => resolve((req.result as GuestConceptProgressRecord[]) ?? []);
      req.onerror = () => reject(req.error ?? new Error("Failed to read guest progress."));
    });
    const map: Record<string, GuestConceptProgressRecord> = {};
    for (const rec of records) {
      if (rec && typeof rec.conceptSlug === "string") {
        map[rec.conceptSlug] = rec;
      }
    }
    return { ok: true, storageAvailable: true, data: map, error: null };
  } catch (err) {
    return {
      ok: false,
      storageAvailable: false,
      data: {},
      error:
        err instanceof Error
          ? err.message
          : "Local browser storage is unavailable; progress cannot be saved permanently.",
    };
  } finally {
    db?.close();
  }
}

export async function getGuestConceptProgress(
  conceptSlug: string,
): Promise<GuestStorageResult<GuestConceptProgressRecord | null>> {
  let db: IDBDatabase | null = null;
  try {
    db = await openGuestDatabase();
    const record = await new Promise<GuestConceptProgressRecord | null>((resolve, reject) => {
      const tx = db!.transaction(STORE_NAME, "readonly");
      const store = tx.objectStore(STORE_NAME);
      const req = store.get(conceptSlug);
      req.onsuccess = () =>
        resolve((req.result as GuestConceptProgressRecord | undefined) ?? null);
      req.onerror = () => reject(req.error ?? new Error("Failed to read concept progress."));
    });
    return { ok: true, storageAvailable: true, data: record, error: null };
  } catch (err) {
    return {
      ok: false,
      storageAvailable: false,
      data: null,
      error:
        err instanceof Error
          ? err.message
          : "Local browser storage is unavailable; progress cannot be saved permanently.",
    };
  } finally {
    db?.close();
  }
}

export async function markGuestTheoryCompleted(
  conceptSlug: string,
): Promise<GuestStorageResult<GuestConceptProgressRecord>> {
  let db: IDBDatabase | null = null;
  try {
    db = await openGuestDatabase();
    const nowIso = new Date().toISOString();
    const updated = await new Promise<GuestConceptProgressRecord>((resolve, reject) => {
      const tx = db!.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const getReq = store.get(conceptSlug);
      let resultRecord: GuestConceptProgressRecord | null = null;

      getReq.onsuccess = () => {
        const existing = (getReq.result as GuestConceptProgressRecord | undefined) ?? null;
        const base = existing ?? createEmptyRecord(conceptSlug, nowIso);
        resultRecord = {
          ...base,
          theoryCompleted: true,
          theoryCompletedAt: base.theoryCompletedAt ?? nowIso,
          lastActivity: "theory_completed",
          updatedAt: nowIso,
        };
        store.put(resultRecord);
      };
      getReq.onerror = () =>
        reject(getReq.error ?? new Error("Failed to read guest theory progress."));
      tx.oncomplete = () => {
        if (resultRecord) {
          resolve(resultRecord);
        } else {
          reject(new Error("Guest theory progress transaction completed without a record."));
        }
      };
      tx.onerror = () =>
        reject(tx.error ?? new Error("Failed to save guest theory completion."));
    });
    notifyGuestProgressChanged();
    return { ok: true, storageAvailable: true, data: updated, error: null };
  } catch (err) {
    return {
      ok: false,
      storageAvailable: false,
      data: null,
      error:
        err instanceof Error
          ? err.message
          : "Local browser storage is unavailable; progress cannot be saved permanently.",
    };
  } finally {
    db?.close();
  }
}

export async function saveGuestQuizAttempt(
  attempt: GuestQuizAttemptRecord,
): Promise<GuestStorageResult<GuestConceptProgressRecord>> {
  let db: IDBDatabase | null = null;
  try {
    db = await openGuestDatabase();
    const nowIso = new Date().toISOString();
    const updated = await new Promise<GuestConceptProgressRecord>((resolve, reject) => {
      const tx = db!.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      const getReq = store.get(attempt.conceptSlug);
      let resultRecord: GuestConceptProgressRecord | null = null;

      getReq.onsuccess = () => {
        const existing = (getReq.result as GuestConceptProgressRecord | undefined) ?? null;
        const base = existing ?? createEmptyRecord(attempt.conceptSlug, nowIso);
        const alreadySaved = base.attempts.some((a) => a.attemptId === attempt.attemptId);
        const nextAttempts = alreadySaved
          ? base.attempts
          : [attempt, ...base.attempts].slice(0, MAX_LOCAL_ATTEMPTS_PER_CONCEPT);
        const nextBest =
          base.bestQuizScore === null
            ? attempt.scorePercent
            : Math.max(base.bestQuizScore, attempt.scorePercent);
        const nextPassed = base.quizPassed || attempt.passed;

        resultRecord = {
          ...base,
          bestQuizScore: nextBest,
          quizPassed: nextPassed,
          quizPassedAt: base.quizPassedAt ?? (attempt.passed ? attempt.submittedAt : null),
          quizVersionNumber: attempt.versionNumber,
          attempts: nextAttempts,
          lastActivity: attempt.passed ? "quiz_passed" : "quiz_attempted",
          updatedAt: nowIso,
        };
        store.put(resultRecord);
      };
      getReq.onerror = () =>
        reject(getReq.error ?? new Error("Failed to read guest quiz progress."));
      tx.oncomplete = () => {
        if (resultRecord) {
          resolve(resultRecord);
        } else {
          reject(new Error("Guest quiz progress transaction completed without a record."));
        }
      };
      tx.onerror = () =>
        reject(tx.error ?? new Error("Failed to save guest quiz progress."));
    });
    notifyGuestProgressChanged();
    return { ok: true, storageAvailable: true, data: updated, error: null };
  } catch (err) {
    return {
      ok: false,
      storageAvailable: false,
      data: null,
      error:
        err instanceof Error
          ? err.message
          : "Local browser storage is unavailable; progress cannot be saved permanently.",
    };
  } finally {
    db?.close();
  }
}

export async function resetGuestProgress(): Promise<GuestStorageResult<boolean>> {
  let db: IDBDatabase | null = null;
  try {
    db = await openGuestDatabase();
    await new Promise<void>((resolve, reject) => {
      const tx = db!.transaction(STORE_NAME, "readwrite");
      const store = tx.objectStore(STORE_NAME);
      store.clear();
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error ?? new Error("Failed to clear guest progress."));
    });
    notifyGuestProgressChanged();
    return { ok: true, storageAvailable: true, data: true, error: null };
  } catch (err) {
    return {
      ok: false,
      storageAvailable: false,
      data: false,
      error:
        err instanceof Error
          ? err.message
          : "Local browser storage is unavailable; unable to reset guest progress.",
    };
  } finally {
    db?.close();
  }
}
