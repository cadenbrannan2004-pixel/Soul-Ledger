import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { Tooltip } from "@base-ui/react/tooltip";
import { Builds, Probability, Purchases, Scoreboard, Threats } from "./Panels";
import { mockMatch } from "./mock/match";
import { cost } from "./art";

const match = mockMatch();
afterEach(cleanup);

test("scoreboard pairs opponents and shows both inventories", () => {
  render(
    <Tooltip.Provider>
      <Scoreboard {...match} />
    </Tooltip.Provider>,
  );
  for (const table of screen.getAllByRole("table")) {
    expect(within(table).getAllByRole("rowheader")).toHaveLength(6);
    expect(within(table).getAllByRole("button")).toHaveLength(24);
  }
  screen.getByText("Hidden King 3");
  screen.getByText("Archmother 1");
  screen.getByText("+1,500");
  screen.getByText("-1,500");
});
test("probability shows latest estimate, trend and factors", () => {
  render(<Probability {...match.forecast} />);
  screen.getByText("64%");
  screen.getByRole("img", { name: /50% to 64%/ });
  screen.getByText("Team soul advantage");
});
test("threats identify the spike", () => {
  render(<Threats threats={match.threats} />);
  screen.getByText("Seven");
  expect(screen.getByRole("alert").textContent).toContain("Spirit Burn");
});
test("counter and next purchase show gains and suppress placeholder prices", () => {
  render(<Purchases purchases={match.purchases} />);
  screen.getByText("Spirit Resilience");
  screen.getByText("Knockdown");
  screen.getByText("+4.2% win");
  expect(cost({ ...match.purchases[0].item, tier: 5, cost: 9999 })).toBe("—");
});
test("copy the selected build ID", async () => {
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", {
    value: { writeText },
    configurable: true,
  });
  render(
    <Tooltip.Provider>
      <Builds builds={match.builds} />
    </Tooltip.Provider>,
  );
  fireEvent.click(screen.getByRole("button", { name: "Copy Build ID 281643" }));
  await screen.findByText("Copied");
  expect(writeText).toHaveBeenCalledWith("281643");
});
test("CS per minute starts at zero for both teams", () => {
  render(
    <Tooltip.Provider>
      <Scoreboard {...match} seconds={0} />
    </Tooltip.Provider>,
  );
  expect(screen.getAllByText("0.0")).toHaveLength(12);
});
test("each probability chart references its own gradient", () => {
  render(
    <>
      <Probability {...match.forecast} />
      <Probability {...match.forecast} />
    </>,
  );
  const ids = screen.getAllByRole("img").map((chart) => {
    const id = chart.querySelector("linearGradient")!.id;
    expect(chart.querySelector("polygon")?.getAttribute("fill")).toBe(
      `url(#${id})`,
    );
    return id;
  });
  expect(new Set(ids).size).toBe(2);
});
