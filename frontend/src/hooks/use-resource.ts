"use client";

/**
 * 읽기 API의 data/loading/error/refresh 상태를 공통 관리한다.
 * 첫 요청은 전체 로딩 상태로, 화면을 유지한 재조회는 silent 함수로 구분한다.
 */
import { useCallback, useEffect, useState } from "react";

export function useResource<T>(loader: () => Promise<T>, dependencies: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    // 명시적 새로고침은 기존 오류를 지우고 로딩 UI를 보여준다.
    setLoading(true);
    setError(null);
    try {
      setData(await loader());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "데이터를 불러오지 못했습니다.");
    } finally {
      setLoading(false);
    }
  }, dependencies); // eslint-disable-line react-hooks/exhaustive-deps

  const refreshSilently = useCallback(async () => {
    // 주기 갱신은 현재 데이터를 유지해 화면 전체가 깜빡이지 않게 한다.
    try {
      setData(await loader());
      setError(null);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "데이터를 불러오지 못했습니다.");
    }
  }, dependencies); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { data, error, loading, refresh, refreshSilently };
}
