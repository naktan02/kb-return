import { StarFriend } from "./brand";

export function LoadingState({ label = "받을 수 있는 혜택을 찾고 있어요" }: { label?: string }) {
  return (
    <div className="loadingState" role="status">
      <div className="loadingOrbit">
        <StarFriend friend="ager" pose={2} motion="curious" />
      </div>
      <strong>{label}</strong>
      <span>잠시만 기다리면 내게 맞는 혜택을 확인할 수 있어요.</span>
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
