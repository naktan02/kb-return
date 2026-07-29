# 운영·배포·롤백

## 배포 단위

- `kbreturn-api`
- `kbreturn-worker`
- `kbreturn-web`
- `kbreturn-postgres`
- `kbreturn-redis`
- `kbreturn-gateway`

Gateway만 `aegis-origin`에 연결하고 DB·Redis·API는 내부 네트워크에 둔다.

## 영속 경로

```text
/mnt/server_storage/kbreturn/
├── .env
├── fonts/
├── postgres/
├── redis/
└── backups/
```

소스 릴리스:

```text
/opt/services/30X_KB_Re-Turn_4_KB_AI_Challenge/
├── releases/<git-sha>/
└── current -> releases/<git-sha>
```

## 배포

1. DB 백업과 현재 SHA를 기록한다.
2. `git archive`로 정확한 커밋을 패키징한다.
3. `deploy-release.sh <sha> <archive>`를 실행한다.
4. migration 완료 후 API·웹 준비상태를 기다린다.
5. `/health/live`, `/health/ready`, 첫 화면을 확인한다.
6. Cloudflare Tunnel ingress와 마지막 catch-all을 확인한다.

공유 VM 보호를 위해 웹 빌드는 Node heap 768MB, 낮은 CPU·I/O 우선순위,
`COMPOSE_PARALLEL_LIMIT=1`로 실행한다. 배포 성공 후 24시간이 지난 미사용
BuildKit 캐시만 정리하며 실행 이미지와 볼륨은 prune 대상에 포함하지 않는다.
API·워커·웹·DB·Redis·Gateway에는 서비스별 memory/swap 상한을 적용한다.

## 롤백

```bash
./ops/scripts/rollback.sh <previous-sha>
```

스키마는 expand/contract를 지켜 이전 앱이 새 스키마에서 동작하도록 한다. 파괴적 컬럼 제거는 다음 릴리스 이후 별도 작업으로 수행한다.

## 점검

```bash
docker compose ps
docker compose logs --tail=200 api worker gateway
./ops/scripts/verify.sh http://127.0.0.1:18080 <sha>
```

로그에서 고객명·토큰·KOMSCO 키·HMAC·LLM 키를 출력하지 않는다.

## 일별 정합성 확인

일별로 수신 이벤트 수, 계산 완료 수, 혜택원장 합계, 알림 발행 수를 비교한다. 차이가 있으면 자동 보정하지 않고 `reconciliation_issues`에 격리한 후 원인 코드와 재처리 실행을 남긴다.
