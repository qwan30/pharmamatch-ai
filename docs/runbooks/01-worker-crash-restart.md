# Worker crash or restart

The staging and production demo deployment jobs require separate, ephemeral Linux x64 runners labeled `pm-staging-deploy` and `pm-production-demo-deploy`. Restrict each runner group to the protected deployment workflow and use an egress address in its cluster's authorized network. Do not open the cluster to arbitrary runner addresses.

Each worker readiness probe expects a reply from that worker through the configured broker. A live process with a failed probe warrants a broker connectivity, certificate and queue check. Rollout smoke requires the current generation and all replicas of the AI API and six worker deployments to be available.

Open **Operations → Processing jobs** with an authorized account. Record the job ID, stage, last attempt, trace ID, lease expiry, and fence. Identify the affected worker from the stage and check its local logs with `docker compose -p pmwp01 --env-file .env.wp01 logs --tail 100 <worker-service>`.

Restore the failed worker and let the dispatcher reconcile expired leases. Confirm that the next attempt advances the fence and that an expired attempt cannot commit. Use the job's Retry action only when its state permits it. Keep the job history and outbox intact.

Verify the business result appears once, even if the broker delivered the task again. For a local synthetic drill, run `make test-faults TEST_FILTER=async` and retain `artifacts/wp01/fault-injection.log`.
