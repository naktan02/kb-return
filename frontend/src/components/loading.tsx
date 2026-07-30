/**
 * 데이터 읽기 화면이 공유하는 로딩·오류 상태다.
 * 오류 문구와 다시 시도 동작을 페이지마다 다르게 구현하지 않도록 한곳에 모은다.
 */
import { StarFriend } from "./brand";

export function LoadingState({
  label = "KB Re:Turn이 받을 수 있는 혜택을 찾고 있어요",
}: {
  label?: string;
}) {
  return (
    <div className="loadingState" role="status">
      <div className="loadingOrbit">
        <StarFriend friend="bibi" pose={0} motion="care" />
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
      <div className="errorCharacterHalo">
        <StarFriend friend="ager" pose={2} motion="curious" />
      </div>
      <strong>{message}</strong>
      {retry && (
        <button type="button" onClick={retry}>
          다시 불러오기
        </button>
      )}
    </div>
  );
}
