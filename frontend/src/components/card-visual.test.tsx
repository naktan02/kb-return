import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CardVisual } from "./card-visual";

describe("CardVisual", () => {
  it("공식 KB 카드 이미지를 렌더링한다", () => {
    render(
      <CardVisual name="노리2 체크카드" code="KB-NORI2-KBPAY" accent="#ffbc00" />,
    );
    const image = screen.getByAltText("노리2 체크카드 실제 카드");
    expect(image).toBeInTheDocument();
    expect(image).toHaveAttribute("src", "/cards/KB-NORI2-KBPAY.png");
  });
});
