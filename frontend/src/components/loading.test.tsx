import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ErrorState, LoadingState } from "./loading";

describe("공통 로딩·오류 상태", () => {
  it("로딩 중에는 차분한 심쿵비비 포즈를 보여준다", () => {
    render(<LoadingState label="혜택을 살펴보고 있어요" />);

    const character = screen.getByRole("img", { name: /심쿵비비/ });
    expect(character.style.getPropertyValue("--friend-image")).toBe(
      'url("/brand/starfriends-lamu-pose-0.png")',
    );
    expect(screen.queryByRole("img", { name: /포스아거/ })).not.toBeInTheDocument();
  });

  it("오류가 발생하면 놀란 포즈와 복구 동작을 함께 보여준다", () => {
    const retry = vi.fn();
    render(<ErrorState message="화면을 불러오지 못했어요" retry={retry} />);

    const character = screen.getByRole("img", { name: /포스아거/ });
    expect(character.style.getPropertyValue("--friend-image")).toBe(
      'url("/brand/starfriends-bibi-pose-2.png")',
    );

    fireEvent.click(screen.getByRole("button", { name: "다시 불러오기" }));
    expect(retry).toHaveBeenCalledOnce();
  });
});
