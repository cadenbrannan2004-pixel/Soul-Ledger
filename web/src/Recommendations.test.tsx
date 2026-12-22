import {
  act,
  cleanup,
  fireEvent,
  render,
  renderHook,
  waitFor,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { BuildId } from "./BuildId";
import { useBuilds } from "./api";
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
  vi.useRealTimers();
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
  expect(screen.queryByText("Enemy fit")).toBeNull();
  const [first, second] = screen.getAllByRole("article");
  const card = within(first);
  card.getByText("Old");
  card.getByText(/Proven/);
  expect(card.queryByText("Extra Spirit")).toBeNull();
  fireEvent.click(card.getByRole("button", { name: /420 JAMSIDE/ }));
  card.getByText(/2.0 points after allowing for luck/);
  card.getByText(
    /Won 57.6% of 102,312 games across 32,571 players, 2.5 points above the 55.1% average/,
  );
  within(second).getByText("262104");
  fireEvent.click(card.getByRole("button", { name: "Copy Build ID 951864" }));
  await card.findByText("Copied");
  expect(writeText).toHaveBeenCalledWith("951864");
  screen.getByText(/Hero average with community builds · 55.1% wins/);
  card.getByText(/Unlock Fixation → Fixation \+1 AP/);
  card.getByText("Extra Spirit");
});

test("enemy fit adds the six opponents without changing rank", async () => {
  const fetch = responses(ranking, {
    ...ranking,
    builds: [{ ...ranking.builds[0], fit }, ranking.builds[1]],
  });
  render(
    <CommunityBuilds heroes={heroes} heroId={13} enemies={draft.enemy_team} />,
  );
  await screen.findByText("951864");
  expect(screen.queryByText("High health")).toBeNull();
  fireEvent.click(screen.getByText("Enemy fit"));
  fireEvent.click(screen.getByRole("button", { name: /420 JAMSIDE/ }));
  await screen.findByText("High health");
  screen.getByText(/from Victor, Mo & Krill, Abrams/);
  screen.getByText("Spirit Resilience · All");
  screen.getByText("Spellbreaker · All except Dynamo");
  expect(
    screen.getByText("Enemy fit by build").classList.contains("srOnly"),
  ).toBe(true);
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
  fireEvent.click(screen.getByRole("button", { name: "Recommended items" }));
  const error = await screen.findByText("History unavailable");
  expect(
    screen.getByText("Who Counters You").compareDocumentPosition(error) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Community builds" }));
  await screen.findByText("951864");
  screen.getByText("52.6%");
  screen.getByText("Retry recommended items").focus();
  fireEvent.click(screen.getByText("Retry recommended items"));
  await screen.findByText("Toxic Bullets");
  await waitFor(() =>
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { name: "Recommended items" }),
    ),
  );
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
  expect(screen.queryByText("Skipped purchases")).toBeNull();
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
    expect(screen.queryByText("Retry recommended items")).toBeNull();
  },
);
test.each(["insufficient_evidence", "unavailable"])(
  "builds distinguish %s from a failed request",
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
    render(<CommunityBuilds heroes={heroes} heroId={13} />);
    await screen.findByText("No builds today.");
    screen.getByText("Using saved data.");
    if (status === "insufficient_evidence") {
      expect(screen.queryByText("Retry builds")).toBeNull();
      return;
    }
    fireEvent.click(screen.getByText("Retry builds"));
    await screen.findByText("Try later.");
    fireEvent.click(screen.getByText("Retry builds"));
    await screen.findByText("951864");
    await waitFor(() =>
      expect(document.activeElement).toBe(
        screen.getByRole("heading", { name: "Community builds" }),
      ),
    );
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
      <CommunityBuilds heroes={heroes} heroId={13} />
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
      <CommunityBuilds heroes={heroes} heroId={67} />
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
    answers: [
      {
        ...fit[0].answers[0],
        optional: true,
        enemy_ids: [66],
        after_upgrade: [66],
      },
    ],
    unanswered: [6],
    text: "Deliberately unrelated legacy sentence.",
  };
  responses(
    { ...ranking, builds: [build] },
    { ...ranking, builds: [{ ...build, fit: [note] }] },
  );
  render(
    <CommunityBuilds heroes={heroes} heroId={13} enemies={draft.enemy_team} />,
  );
  await screen.findByText("951864");
  fireEvent.click(screen.getByText("Enemy fit"));
  fireEvent.click(screen.getByRole("button", { name: /420 JAMSIDE/ }));
  await screen.findByText(/No confirmed answer to Abrams\.$/);
  screen.getByText(/may still have one/);
  screen.getByText("Crippling Headshot (optional) · Victor (after an upgrade)");
  expect(screen.queryByText(/legacy sentence/)).toBeNull();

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

test("fit retries independently and survives equivalent rosters and toggling", async () => {
  const fetch = responses(
    ranking,
    Response.json({ detail: "Fit unavailable" }, { status: 503 }),
    { ...ranking, builds: [ranking.builds[1], { ...ranking.builds[0], fit }] },
  );
  const view = render(
    <CommunityBuilds heroes={heroes} heroId={13} enemies={draft.enemy_team} />,
  );
  const toggle = await screen.findByRole("button", { name: "Enemy fit" });
  fireEvent.click(toggle);
  screen.getByText("Checking enemy fit…");
  screen.getByText("951864");
  fireEvent.click(await screen.findByText("Retry enemy fit"));
  screen.getByText("951864");
  fireEvent.click(screen.getByRole("button", { name: /420 JAMSIDE/ }));
  await screen.findByText(/Lady Geist \(after an upgrade\)/);
  screen.getByText("Indomitable · All except Dynamo");
  view.rerender(
    <CommunityBuilds
      heroes={heroes}
      heroId={13}
      enemies={[...draft.enemy_team]}
    />,
  );
  within(screen.getAllByRole("article")[0]).getByText("High health");
  fireEvent.click(toggle);
  expect(toggle.getAttribute("aria-pressed")).toBe("false");
  expect(screen.queryByText("High health")).toBeNull();
  screen.getByText("951864");
  fireEvent.click(toggle);
  screen.getByText("High health");
  expect(fetch).toHaveBeenCalledTimes(3);
});

test("copy feedback resets after a pause and on ID changes", async () => {
  vi.useFakeTimers();
  vi.stubGlobal("navigator", {
    clipboard: { writeText: vi.fn().mockResolvedValue(undefined) },
  });
  const view = render(<BuildId id={42} />);
  const copy = async () => {
    await act(async () => {
      fireEvent.click(screen.getByText("Copy ID"));
    });
    screen.getByText("Copied");
  };
  await copy();
  act(() => vi.advanceTimersByTime(3000));
  expect(screen.queryByText("Copied")).toBeNull();
  await copy();
  view.rerender(<BuildId id={43} />);
  expect(screen.queryByText("Copied")).toBeNull();
  expect(vi.getTimerCount()).toBe(0);
});

test("a plan without purchases groups minor threats and accounts for several enemies", async () => {
  responses({
    ...plan,
    purchases: [],
    status: "no_special_purchases",
    skipped: [{ ...plan.skipped[0], enemy_ids: [6, 11] }],
  });
  render(<BuyPlan draft={draft} heroes={heroes} />);
  fireEvent.click(await screen.findByText("Threats considered"));
  screen.getByText(/These enemies/);
  expect(screen.queryByText("Other threats considered")).toBeNull();
});

test("a skipped purchase has its own section alongside minor threats", async () => {
  responses({
    ...plan,
    skipped: [
      { ...plan.skipped[0], reason: "no_supported_item" },
      ...plan.skipped.slice(1),
    ],
  });
  render(<BuyPlan draft={draft} heroes={heroes} />);
  const box = (await screen.findByText("Skipped purchases")).closest(
    "section",
  )!;
  within(box).getByText(/No reliable counter item/);
  expect(box.contains(screen.getByText("Other threats considered"))).toBe(
    false,
  );
});

test.each([true, false])(
  "warnings never offer a retry (unique: %s)",
  async (unique) => {
    const saved = "Using saved ranking data.";
    const extra = "No reviewed traits for Mina.";
    responses(
      { ...ranking, warnings: [saved] },
      { ...ranking, warnings: unique ? [saved, extra] : [saved] },
    );
    render(
      <CommunityBuilds
        heroes={heroes}
        heroId={13}
        enemies={draft.enemy_team}
      />,
    );
    fireEvent.click(await screen.findByText("Enemy fit"));
    expect(
      (await screen.findByText("Enemy fit loaded.")).classList.contains(
        "srOnly",
      ),
    ).toBe(true);
    screen.getByText(saved);
    expect(screen.queryByText("Retry builds")).toBeNull();
    expect(!!screen.queryByText(extra)).toBe(unique);
    expect(screen.queryByText("Retry enemy fit")).toBeNull();
  },
);

test("an empty enemy roster requests only the hero", async () => {
  const fetch = responses(ranking);
  const { result } = renderHook(() => useBuilds(13, []));
  await waitFor(() => expect(result.current.data).toBeDefined());
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({
    hero_id: 13,
  });
});
