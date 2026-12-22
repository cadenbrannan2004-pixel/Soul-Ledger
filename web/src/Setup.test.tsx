import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";
import { Results } from "./Results";
import { initialRoster, heroes } from "./mock/match";
import type { Prediction } from "./model";

const catalog = [
  ...initialRoster,
  heroes.find((h) => h.name === "Pocket")!,
  { ...initialRoster[0], id: 999, name: "Hidden", selectable: false },
];
const ids = initialRoster.map((h) => h.id);
const draft = {
  your_team: ids.slice(0, 6),
  enemy_team: ids.slice(6),
  hero_id: ids[0],
  side: null,
};
const result: Prediction = {
  side: null,
  win_probability: 0.512,
  base_probability: 0.5,
  other: -0.008,
  factors: [
    {
      key: "picks",
      text: "Abrams stands out.",
      contribution: 0.03,
      favors: "your team",
    },
    {
      key: "matchups",
      text: "Your team has better historical matchups.",
      contribution: -0.01,
      favors: "enemy team",
    },
  ],
  warnings: [],
  threats: ids
    .slice(6)
    .reverse()
    .map((hero_id, i) => ({
      hero_id,
      slot: 6 + i,
      score: 6 - i,
      matchup_points: 6 - i,
      economy_points: 0,
      item_points: 0,
      counters_you: i === 1,
      matchup_rate: 0.55,
      expected_rate: 0.5,
      matches: 2000,
      net_worth: null,
      item_souls: null,
      reason_kind: "matchup",
      reason: "Reason " + i,
    })),
};
function setup() {
  const fetch = vi
    .fn<typeof globalThis.fetch>()
    .mockResolvedValueOnce(Response.json(catalog));
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  return fetch;
}
async function fill() {
  await screen.findByText("Pick your hero");
  for (const h of initialRoster)
    fireEvent.click(screen.getByRole("button", { name: h.name }));
}
function view() {
  fireEvent.click(screen.getByRole("button", { name: "View matchup" }));
}
async function choose(label: string, name: string) {
  const trigger = screen.getByRole("combobox", { name: new RegExp(label) });
  fireEvent.keyDown(trigger, { key: "ArrowDown" });
  const option = await screen.findByRole("option", { name });
  fireEvent.pointerDown(option, { pointerType: "mouse" });
  fireEvent.click(option);
}
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("selectable heroes only, keyboard search, remove and refill a slot, no duplicate picks", async () => {
  const fetch = setup();
  screen.getByText("Loading heroes…");
  const search = await screen.findByRole("searchbox", {
    name: "Search heroes",
  });
  expect(fetch.mock.calls[0][0]).toBe("/api/heroes");
  expect(screen.queryByText("Hidden")).toBeNull();
  expect(
    screen.getByRole<HTMLButtonElement>("button", { name: "View matchup" })
      .disabled,
  ).toBe(true);
  fireEvent.change(search, { target: { value: "haZe" } });
  fireEvent.keyDown(search, { key: "Enter" });
  expect(
    screen.getByRole<HTMLButtonElement>("button", { name: "Haze" }).disabled,
  ).toBe(true);
  expect((search as HTMLInputElement).value).toBe("");
  fireEvent.click(screen.getByRole("button", { name: /Remove Haze/ }));
  fireEvent.click(screen.getByRole("button", { name: "Pocket" }));
  screen.getByRole("button", { name: /slot 1, you: Remove Pocket/ });
  fireEvent.click(screen.getByText("Reset"));
  screen.getByText("Pick your hero");
  expect(fetch).toHaveBeenCalledTimes(1);
});

test("Enter skips a picked hero and takes the next search match", async () => {
  setup();
  const search = await screen.findByRole("searchbox");
  fireEvent.click(screen.getByRole("button", { name: "Haze" }));
  fireEvent.change(search, { target: { value: "a" } });
  fireEvent.keyDown(search, { key: "Enter" });
  screen.getByRole("button", { name: /slot 2: Remove Abrams/ });
});

test("posts the draft, shows factors, points and all threats in server order by hero ID", async () => {
  const fetch = setup().mockResolvedValueOnce(Response.json(result));
  await fill();
  view();
  screen.getByText("Calculating matchup…");
  await screen.findByText("51.2%");
  const [path, options] = fetch.mock.calls[1];
  expect(path).toBe("/api/matchup");
  expect(options?.method).toBe("POST");
  expect(JSON.parse(String(options?.body))).toEqual(draft);
  expect(screen.getByRole("status").textContent).toContain("51.2%");
  screen.getByText("Favors your team");
  screen.getByText("Favors enemy team");
  screen.getByText("Your team has better historical matchups.");
  screen.getByText("+3.0 pp");
  screen.getByText("−1.0 pp");
  screen.getByText("Other factors");
  screen.getByText("−0.8 pp");
  expect(screen.queryByText(/No strong counters/)).toBeNull();
  const rows = screen.getAllByRole("listitem");
  expect(rows).toHaveLength(6);
  rows.forEach((row, i) => {
    within(row).getByText(initialRoster[11 - i].name);
    within(row).getByText("Reason " + i);
    expect(Boolean(within(row).queryByText("Counters you"))).toBe(i === 1);
  });
  expect(
    screen.queryByRole("heading", { name: "Community builds" }),
  ).toBeNull();
  expect(
    screen.queryByText(/Scoreboard|Item recommendations|behind|Power spike/i),
  ).toBeNull();
});

test.each([
  ["Hidden King", "Team0"],
  ["Archmother", "Team1"],
])(
  "choose your hero and %s, then edit without losing picks",
  async (label, side) => {
    const fetch = setup().mockResolvedValueOnce(
      Response.json({ ...result, side }),
    );
    await fill();
    await choose("Your hero", "Abrams");
    await choose("Your side", label);
    view();
    await screen.findByText("51.2%");
    expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({
      ...draft,
      hero_id: ids[1],
      side,
    });
    screen.getByRole("heading", { name: `${label} · Your team` });
    screen.getByRole("heading", { name: "Abrams" });
    fireEvent.click(screen.getByText(/Edit roster/));
    screen.getByRole("button", { name: /slot 2, you: Remove Abrams/ });
    screen.getByText(label);
    screen.getByText("Teams ready");
  },
);

test.each([
  [0.48, "Behind"],
  [0.4896, "About even"],
  [0.49, "About even"],
  [0.51, "About even"],
  [0.5104, "About even"],
  [0.52, "Ahead"],
] as const)(
  "shows the outlook for %s and an empty counter summary",
  async (win_probability, outlook) => {
    const threats = result.threats.map((t) => ({ ...t, counters_you: false }));
    setup().mockResolvedValueOnce(
      Response.json({ ...result, win_probability, threats }),
    );
    await fill();
    view();
    await screen.findByText(outlook);
    screen.getByText("No strong counters in this draft.");
    expect(screen.getAllByRole("listitem")).toHaveLength(6);
  },
);

test("no factors still shows the remainder and names each unmodeled hero", async () => {
  setup().mockResolvedValueOnce(
    Response.json({
      ...result,
      factors: [],
      other: 0.012,
      warnings: [
        { code: "unmodeled_pick", hero_id: ids[0], hero_name: "Haze" },
      ],
    }),
  );
  await fill();
  view();
  await screen.findByText(/No single factor/);
  screen.getByText("+1.2 pp");
  screen.getByText(/picking Haze/);
});

test.each([
  [0.0002, "+<0.1 pp", "up"],
  [-0.0002, "−<0.1 pp", "down"],
  [Number.EPSILON, "0.0 pp", ""],
  [-Number.EPSILON, "0.0 pp", ""],
] as const)("formats a tiny remainder of %s", async (other, text, color) => {
  setup().mockResolvedValueOnce(Response.json({ ...result, other }));
  await fill();
  view();
  expect((await screen.findByText(text)).className).toBe(color);
});

test("service down while loading heroes, then retry", async () => {
  const fetch = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("Failed to fetch"))
    .mockResolvedValueOnce(Response.json(catalog));
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  await screen.findByText(/Start the local API/);
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByText("Pick your hero");
});

test.each([
  [500, "", /Start the local API/],
  [
    503,
    "Win model unavailable. Restore models/win_model.json from Git and restart SoulLedger.",
    /Restore models\/win_model.json from Git/,
  ],
  [
    503,
    "Matchup data unavailable. Check the Deadlock API connection and retry.",
    /Matchup data unavailable/,
  ],
  [400, "Unknown hero IDs", /Invalid roster/],
  [422, "Invalid field", /Invalid roster/],
] as const)(
  "matchup error %s %s keeps roster for retry",
  async (status, detail, message) => {
    const fetch = setup()
      .mockResolvedValueOnce(
        detail
          ? Response.json({ detail }, { status })
          : new Response("", { status }),
      )
      .mockResolvedValueOnce(Response.json(result));
    await fill();
    view();
    await screen.findByText(message);
    screen.getByText("Retry matchup").focus();
    fireEvent.click(screen.getByText("Retry matchup"));
    await screen.findByText("51.2%");
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", { name: "Win probability" }),
      ),
    );
    expect(fetch.mock.calls[2][1]?.body).toBe(JSON.stringify(draft));
  },
);

test("a stalled hero list times out and can be retried", async () => {
  vi.useFakeTimers();
  const fetch = vi
    .fn<typeof globalThis.fetch>()
    .mockReturnValueOnce(new Promise(() => {}))
    .mockResolvedValueOnce(Response.json(catalog));
  vi.stubGlobal("fetch", fetch);
  render(<App />);
  act(() => vi.advanceTimersByTime(10_000));
  screen.getByText("Loading heroes…");
  act(() => vi.advanceTimersByTime(5_000));
  expect(fetch.mock.calls[0][1]?.signal?.aborted).toBe(true);
  screen.getByText(/too long/);
  vi.useRealTimers();
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByText("Pick your hero");
});

test("a timed-out matchup resolving after Retry cannot overwrite the new result", async () => {
  let finish!: (response: Response) => void;
  const old = new Promise<Response>((resolve) => {
    finish = resolve;
  });
  const fetch = setup()
    .mockReturnValueOnce(old)
    .mockResolvedValueOnce(Response.json(result));
  await fill();
  vi.useFakeTimers();
  view();
  act(() => vi.advanceTimersByTime(15_000));
  expect(fetch.mock.calls[1][1]?.signal?.aborted).toBe(true);
  screen.getByText(/too long/);
  vi.useRealTimers();
  fireEvent.click(screen.getByText("Retry matchup"));
  await screen.findByText("51.2%");
  expect(fetch.mock.calls[2][1]?.body).toBe(JSON.stringify(draft));
  await act(async () =>
    finish(Response.json({ ...result, win_probability: 0.99 })),
  );
  screen.getByText("51.2%");
});

test("leaving for the demo cancels a pending matchup silently", async () => {
  const fetch = setup()
    .mockReturnValueOnce(new Promise(() => {}))
    .mockResolvedValueOnce(Response.json(result));
  await fill();
  vi.useFakeTimers();
  view();
  fireEvent.click(screen.getByText("Broadcast demo"));
  expect(fetch.mock.calls[1][1]?.signal?.aborted).toBe(true);
  act(() => vi.advanceTimersByTime(15_000));
  vi.useRealTimers();
  fireEvent.click(screen.getByText(/← Instant Matchup/));
  expect(screen.queryByText(/too long/)).toBeNull();
  await screen.findByText("51.2%");
});

test("changing drafts while results stay mounted hides the old prediction", async () => {
  const fetch = vi
    .fn<typeof globalThis.fetch>()
    .mockResolvedValueOnce(Response.json(result))
    .mockReturnValueOnce(new Promise(() => {}));
  vi.stubGlobal("fetch", fetch);
  const props = { heroes: catalog, onEdit: vi.fn() };
  const { rerender } = render(<Results {...props} draft={draft} />);
  await screen.findByText("51.2%");
  rerender(<Results {...props} draft={{ ...draft, hero_id: ids[1] }} />);
  screen.getByText("Calculating matchup…");
  expect(screen.queryByText("51.2%")).toBeNull();
});

test("late response cannot replace a newer roster", async () => {
  let finish!: (response: Response) => void;
  const old = new Promise<Response>((resolve) => {
    finish = resolve;
  });
  const fetch = setup()
    .mockReturnValueOnce(old)
    .mockResolvedValueOnce(Response.json(result));
  await fill();
  view();
  fireEvent.click(screen.getByText(/Edit roster/));
  expect(fetch.mock.calls[1][1]?.signal?.aborted).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: /Remove Haze/ }));
  fireEvent.click(screen.getByRole("button", { name: "Pocket" }));
  view();
  await screen.findByText("51.2%");
  await act(async () =>
    finish(Response.json({ ...result, win_probability: 0.99 })),
  );
  screen.getByText("51.2%");
  screen.getByRole("heading", { name: "Pocket" });
});

test("simulated match is separate and keeps the real draft", async () => {
  setup();
  fireEvent.click(await screen.findByText("Haze"));
  fireEvent.click(screen.getByText("Broadcast demo"));
  screen.getByText(/Simulated data/);
  screen.getByText("Scoreboard");
  fireEvent.click(screen.getByText(/← Instant Matchup/));
  screen.getByRole("button", { name: /Remove Haze/ });
  expect(screen.queryByText("Scoreboard")).toBeNull();
});

test("the sidebar follows the selected hero through the demo and reset", async () => {
  setup();
  const header = within(screen.getByRole("banner"));
  expect(
    header.getByRole<HTMLButtonElement>("button", {
      name: "Sign in with Steam",
    }).disabled,
  ).toBe(true);
  fireEvent.click(await screen.findByRole("button", { name: "Abrams" }));
  header.getByText("Abrams");
  fireEvent.click(header.getByText("Broadcast demo"));
  header.getByText("Haze");
  fireEvent.click(header.getByText(/Instant Matchup/));
  header.getByText("Abrams");
  fireEvent.click(screen.getByText("Reset"));
  header.getByText("None selected");
});
