/**
 * 위치 권한 실패 시 사용할 기준점과 GPS 좌표의 최소 품질 판정을 제공한다.
 * 데스크톱 여부는 안내 문구에만 쓰며, 기기 종류와 관계없이 유효한 GPS는 우선한다.
 */
export const KB_HEADQUARTERS_LOCATION = {
  name: "KB국민은행 본점",
  address: "서울특별시 영등포구 국제금융로8길 26(여의도동)",
  lat: 37.5208718,
  lng: 126.9279072,
} as const;

const MOBILE_USER_AGENT =
  /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini|Mobile/i;
const DESKTOP_USER_AGENT = /Windows NT|Macintosh|X11|Linux x86_64|CrOS/i;

export function isLikelyDesktopBrowser(
  userAgent: string,
  hasFinePointer: boolean,
): boolean {
  if (MOBILE_USER_AGENT.test(userAgent)) return false;
  return hasFinePointer || DESKTOP_USER_AGENT.test(userAgent);
}

export function isUsableKoreaCoordinate(lat: number, lng: number): boolean {
  return (
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= 33 &&
    lat <= 39 &&
    lng >= 124 &&
    lng <= 132
  );
}
