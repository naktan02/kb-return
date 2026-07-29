import { StarFriend } from "./brand";

export function LoadingState({ label = "혜택을 계산하고 있어요" }: { label?: string }) {
  return (
    <div className="loadingState" role="status">
      <div className="loadingOrbit">
        <StarFriend friend="ager" pose={2} motion="curious" />
      </div>
      <strong>{label}</strong>
      <span>카드별 이용실적과 남은 혜택을 확인하고 있어요.</span>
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
