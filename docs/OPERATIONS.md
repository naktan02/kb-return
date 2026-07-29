# 운영과 배포

## 1. 배포 구성

| 서비스 | 역할 |
| --- | --- |
| `kbreturn-gateway` | 외부 요청 라우팅과 보안 헤더 |
| `kbreturn-web` | Next.js 사용자 화면 |
| `kbreturn-api` | FastAPI |
| `kbreturn-worker` | Outbox·합성 결제·공공데이터 작업 |
| `kbreturn-postgres` | PostgreSQL·PostGIS |
| `kbreturn-redis` | 세션·스트림 보조 |

Gateway만 `aegis-origin` 네트워크에 연결한다. DB·Redis·API는 내부 네트워크에 둔다.

## 2. 릴리스

1. 현재 SHA와 DB 백업을 확인한다.
2. `git archive`로 배포할 커밋을 정확히 패키징한다.
3. `deploy-release.sh <sha> <archive>`를 실행한다.
4. 마이그레이션과 컨테이너 준비상태를 기다린다.
5. Gateway의 `current` 연결을 새 릴리스로 전환한다.
6. 외부 URL, API, 상태 점검과 응답 SHA를 확인한다.

```bash
./ops/scripts/deploy-release.sh <sha> <archive.tar.gz>
./ops/scripts/verify.sh http://127.0.0.1:18080 <sha>
```

배포 결과는 아래 주소에서 직접 확인한다.

- [KB Re:Turn 서비스](https://kbreturn-aichallenge-demo.825722.xyz/)
- [API 문서](https://kbreturn-aichallenge-demo.825722.xyz/api/docs)
- [프로세스 상태](https://kbreturn-aichallenge-demo.825722.xyz/health/live)
- [서비스 준비상태](https://kbreturn-aichallenge-demo.825722.xyz/health/ready)

외부에는 Gateway만 노출하고 DB·Redis·API의 직접 포트는 열지 않는다. 마지막 Tunnel ingress는 catch-all 404로 유지한다.

## 3. 마이그레이션과 롤백

스키마는 expand/contract 순서를 지킨다. 새 컬럼·테이블을 먼저 추가하고 이전 앱과 새 앱이 함께 동작하는 기간을 둔 뒤, 파괴적 제거는 다음 릴리스에서 수행한다.

롤백 후 다음을 확인한다.

- `/health/ready`의 버전이 이전 SHA와 일치하는지
- API와 Web이 기존 스키마에서 정상 응답하는지
- 워커가 남은 Outbox를 이어서 처리하는지

## 4. 상태 점검

```bash
docker compose ps
docker compose logs --tail=200 api worker gateway
curl -fsS https://kbreturn-aichallenge-demo.825722.xyz/health/live
curl -fsS https://kbreturn-aichallenge-demo.825722.xyz/health/ready
```

매일 수신 이벤트 수, 계산 완료 수, 혜택 합계, 알림 발행 수를 비교한다. 차이는 자동으로 덮어쓰지 않고 별도 이슈에 격리한 뒤 원인과 재처리 결과를 남긴다.

## 5. 백업과 자원 관리

- 배포 전 PostgreSQL 백업과 복구 가능 여부 확인
- 실행 이미지·볼륨·사용 중 레이어는 정리 대상에서 제외
- 배포 성공 후 24시간이 지난 미사용 BuildKit 캐시만 정리
- Node 빌드는 heap 768MB, 낮은 CPU·I/O 우선순위, 병렬 빌드 1개
- 컨테이너별 memory/swap 상한 적용
- 이전 정상 릴리스와 직전 DB 백업 유지

## 6. 비밀과 로그

- `.env`, KOMSCO 키, Naver Client Secret, HMAC·LLM 키는 저장소에 넣지 않는다.
- 고객명, 토큰, 원문 인증키, 카드 식별정보를 로그에 남기지 않는다.
- 오류 로그에는 `request_id`, 업무 식별자 해시, 오류 코드, 배포 SHA만 남긴다.
- 회사 WOFF는 저장소 밖의 승인된 폰트 볼륨에서 읽기 전용으로 제공한다.
