import { StarFriend } from "./brand";

export function LoadingState({ label = "혜택을 계산하고 있어요" }: { label?: string }) {
  return (
    <div className="loadingState" role="status">
      <div className="loadingOrbit">
        <StarFriend friend="ager" pose={2} motion="curious" />
      </div>
      <strong>{label}</strong>
      <span>거래시점 KB국민카드 정책을 동일 기준으로 대사합니다.</span>
    </div>
  );
}

export function ErrorState({
  message,
  retry,
}: {
  message: string;
  retry?: () => void;
}) {
  return (
    <div className="errorState" role="alert">
      <span>!</span>
      <strong>{message}</strong>
      {retry && (
        <button type="button" onClick={retry}>
          다시 불러오기
        </button>
      )}
    </div>
  );
}
