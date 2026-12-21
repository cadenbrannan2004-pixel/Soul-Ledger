import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import App from "./App";
import { BuyPlan, CommunityBuilds } from "./Recommendations";
import { Results } from "./Results";
import { heroes } from "./mock/match";
// Recorded from the local service with the README's Haze draft. Keep the
// first two ranked builds and the first build's separately requested fit.
import ranking from "./fixtures/build.json";
import fit from "./fixtures/fit.json";
import plan from "./fixtures/plan.json";

const draft = {
  your_team: [13, 67, 79, 64, 19, 72],
  enemy_team: [63, 66, 4, 18, 6, 11],
  hero_id: 13,
  side: null,
};
function responses(...values: unknown[]) {
  const fetch = vi.fn<typeof globalThis.fetch>();
  for (const value of values)
    fetch.mockResolvedValueOnce(
      value instanceof Response ? value : Response.json(value),
    );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("one hero opens standalone builds in rank order, with copy and path", async () => {
  const fetch = responses(heroes, ranking);
  const writeText = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", {
    clipboard: { writeText },
    userAgent: window.navigator.userAgent,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Haze" }));
  fireEvent.click(screen.getByText("Browse builds"));
  await screen.findByText(ranking.caveat);
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(fetch.mock.calls[1][0]).toBe("/api/builds");
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({
    hero_id: 13,
  });
  expect(screen.queryByText("Check enemy fit")).toBeNull();
  const [first, second] = screen.getAllByRole("article");
  const card = within(first);
  card.getByText("Old");
  card.getByText(/Proven/);
  card.getByText(/57.6% wins · 102,312 games · 32,571 players/);
  within(second).getByText("262104");
  fireEvent.click(card.getByRole("button", { name: "Copy Build ID 951864" }));
  await card.findByText("Copied");
  expect(writeText).toHaveBeenCalledWith("951864");
  fireEvent.click(card.getByText("Ability order & item path"));
  card.getByText(/Unlock Fixation → Fixation \+1 AP/);
  card.getByText("Extra Spirit");
});

test("enemy fit adds the six opponents without changing rank", async () => {
  const fetch = responses(ranking, {
    ...ranking,
    builds: [{ ...ranking.builds[0], fit }, ranking.builds[1]],
  });
  render(<CommunityBuilds heroId={13} enemies={draft.enemy_team} />);
  await screen.findByText("951864");
  expect(screen.queryByText("High health")).toBeNull();
  fireEvent.click(screen.getByText("Check enemy fit"));
  await screen.findByText("High health");
  screen.getByText(/from Victor, Mo & Krill, Abrams:/);
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({
    hero_id: 13,
    enemy_team: draft.enemy_team,
  });
  within(screen.getAllByRole("article")[0]).getByText("951864");
});

test("a failed plan retries alone and shows the recorded purchases", async () => {
  const fetch = responses(
    {
      side: null,
      win_probability: 0.526,
      base_probability: 0.5,
      other: 0.026,
      factors: [],
      warnings: [],
      threats: [],
    },
    new Response(JSON.stringify({ detail: "History unavailable" }), {
      status: 503,
    }),
    ranking,
    plan,
  );
  render(<Results draft={draft} heroes={heroes} onEdit={() => {}} />);
  fireEvent.click(screen.getByText("Show buy plan"));
  await screen.findByText("History unavailable");
  fireEvent.click(screen.getByText("Browse builds"));
  await screen.findByText("951864");
  screen.getByText("52.6%");
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByText("Toxic Bullets");
  expect(fetch.mock.calls.map(([path]) => path)).toEqual([
    "/api/matchup",
    "/api/buy-plan",
    "/api/builds",
    "/api/buy-plan",
  ]);
  expect(JSON.parse(String(fetch.mock.calls[3][1]?.body))).toEqual(draft);
  screen.getByText("Midgame · Healing + High health");
  screen.getByText("Tier 3 · Weapon · 3,200 souls");
  screen.getByText(/Anti-heal · Anti-tank/);
  screen.getByText(plan.purchases[0].reason);
  screen.getByText("Builds from Debuff Reducer");
  screen.getByText("Activate");
  expect(screen.getAllByText("Triggered")).toHaveLength(2);
  expect(screen.queryByText(/Melee damage from/)).toBeNull();
  fireEvent.click(screen.getByText("Other threats considered"));
  screen.getByText(/Melee damage from Abrams/);
  expect(document.body.textContent).not.toMatch(/below_threshold|1\.6\b/);
});

test.each(["insufficient_evidence", "no_special_purchases"])(
  "plan explains %s",
  async (status) => {
    const summary =
      status === "no_special_purchases"
        ? "Follow your usual build."
        : "Too few purchases.";
    responses({ ...plan, purchases: [], skipped: [], summary, status });
    render(<BuyPlan draft={draft} heroes={heroes} />);
    await screen.findByText(summary);
    expect(!!screen.queryByText("Retry")).toBe(
      status === "insufficient_evidence",
    );
  },
);
test.each(["insufficient_evidence", "unavailable"])(
  "builds recover from %s and 503",
  async (status) => {
    responses(
      {
        ...ranking,
        status,
        builds: [],
        summary: "No builds today.",
        warnings: ["Using saved data."],
      },
      Response.json({ detail: "Try later." }, { status: 503 }),
      ranking,
    );
    render(<CommunityBuilds heroId={13} />);
    await screen.findByText("No builds today.");
    screen.getByText("Using saved data.");
    fireEvent.click(screen.getByText("Retry"));
    await screen.findByText("Try later.");
    fireEvent.click(screen.getByText("Retry"));
    await screen.findByText("951864");
  },
);

test("editing cancels both requests and ignores late results", async () => {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>((done) => {
    resolve = done;
  });
  const fetch = responses().mockReturnValue(pending);
  const view = render(
    <>
      <BuyPlan draft={draft} heroes={heroes} />
      <CommunityBuilds heroId={13} />
    </>,
  );
  screen.getByText(/Loading builds/);
  screen.getByText(/Checking counter items/);
  fetch
    .mockResolvedValueOnce(
      Response.json({ ...plan, purchases: [], summary: "New plan" }),
    )
    .mockResolvedValueOnce(
      Response.json({ ...ranking, builds: [], summary: "New builds" }),
    );
  view.rerender(
    <>
      <BuyPlan draft={{ ...draft, hero_id: 67 }} heroes={heroes} />
      <CommunityBuilds heroId={67} />
    </>,
  );
  await screen.findByText("New builds");
  for (const [, options] of fetch.mock.calls.slice(0, 2))
    expect(options?.signal?.aborted).toBe(true);
  await act(async () => resolve(Response.json({ ...plan, ...ranking })));
  screen.getByText("New plan");
  screen.getByText("New builds");
});

test("an unavailable item and unconfirmed fit stay visible without cutoffs", async () => {
  const build = structuredClone(ranking.builds[0]);
  build.item_path[0].items[0].available = false;
  const note = {
    ...fit[0],
    unanswered: [6],
    text: "Healing from Abrams: No confirmed answer to Abrams (looked for 20% healing reduction).",
  };
  responses(ranking, { ...ranking, builds: [{ ...build, fit: [note] }] });
  render(<CommunityBuilds heroId={13} enemies={draft.enemy_team} />);
  await screen.findByText("951864");
  fireEvent.click(screen.getByText("Check enemy fit"));
  await screen.findByText(/No confirmed answer to Abrams\.$/);
  screen.getByText(/may still have one/);
  fireEvent.click(screen.getByText("Ability order & item path"));
  screen.getByText("(unavailable)");
});

test("mixed and untagged purchases keep activation and separate cost advice", async () => {
  const [first, second, third] = plan.purchases;
  responses({
    ...plan,
    purchases: [
      {
        ...first,
        effects: [...first.effects, ...third.effects],
        buy_separately: true,
      },
      { ...second, tag: null, effects: [] },
    ],
  });
  render(<BuyPlan draft={draft} heroes={heroes} />);
  await screen.findByText("Toxic Bullets");
  const [mixed, untagged] = screen.getAllByRole("article");
  within(mixed).getByText("Activate");
  within(mixed).getByText("Triggered");
  within(mixed).getByText(/Buy separately at full price/);
  within(untagged).getByText("Always on");
});
