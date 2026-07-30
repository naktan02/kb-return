/** 스타프렌즈 이름·이미지·그룹 구성이 허용된 브랜드 계약을 지키는지 검증한다. */
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StarFriend, StarFriendsCrew } from "./brand";

describe("StarFriends", () => {
  it("공식 다섯 캐릭터와 금융습관 역할을 함께 보여준다", () => {
    render(<StarFriendsCrew />);

    ["루나키키", "포스아거", "심쿵비비", "롤로라무", "멜랑콜리"].forEach(
      (name) => expect(screen.getByText(name)).toBeInTheDocument(),
    );
    expect(screen.getAllByRole("img")).toHaveLength(5);
  });

  it("캐릭터별 이미지·상태 모션을 결정적으로 매핑한다", () => {
    const view = render(<StarFriend friend="collie" pose={1} motion="grow" />);

    const collie = within(view.container).getByRole("img", { name: /멜랑콜리/ });
    expect(collie).toHaveClass("starFriendMotion--grow");
    expect(collie.style.getPropertyValue("--friend-image")).toBe(
      'url("/brand/starfriends-mello-pose-1.png")',
    );
    expect(collie.style.getPropertyValue("--pose")).toBe("1");
  });
});
