import { describe, expect, it } from "vitest";
import { formatClassLabel, formatPercent } from "@/lib/utils";

describe("NailScan-AI UI utilities", () => {
  it("formats snake_case disease class labels cleanly", () => {
    expect(formatClassLabel("acral_lentiginous_melanoma")).toBe("Acral Lentiginous Melanoma");
    expect(formatClassLabel("healthy_nail")).toBe("Healthy Nail");
    expect(formatClassLabel(null)).toBe("Unavailable");
  });

  it("formats calibrated probabilities accurately without fabricating missing metrics", () => {
    expect(formatPercent(0.984375, 2)).toBe("98.44%");
    expect(formatPercent(null)).toBe("Unavailable");
    expect(formatPercent(undefined)).toBe("Unavailable");
  });
});
