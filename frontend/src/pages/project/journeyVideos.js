/** Guided-journey videos (6.22): the files in /journeys and how their chapters map to the steps of the journey page. */
export const VIDEOS = {
  people: { file: "people", title: "Project team — users and roles", sub: "The administrator creates the Project Director, PCM, Project Manager and Procurement people · first sign-in and own password" },
  constraint: { file: "constraint", title: "Look-ahead → constraint cleared & released", sub: "Import the 4-month look-ahead · action date · task and subtasks · progress to 100 % · closure request · PCM confirms · amount released" },
  "no-issue": { file: "no-issue", title: "No Issue activities confirmation", sub: "PCM request · PD confirms the look-ahead · PM classifies · PCM classifies as a constraint · outcome" },
};
/** For each video chapter, the step of the journey page it belongs to. */
export const CHAPTER_STEP = { people: [0, 1, 1, 1, 2, 2, 3], constraint: [0, 1, 2, 3, 4, 4, 5, 6, 7], "no-issue": [1, 2, 3, 4, 5] };
export const stepToChapter = (kind, step) => { const m = CHAPTER_STEP[kind]; const i = m.findIndex((s) => s >= step); return i < 0 ? m.length - 1 : i; };
export const clock = (s) => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; };
