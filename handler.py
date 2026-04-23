import boto3
import asyncio
import aiohttp
import time
import os

route53 = boto3.client('route53')
apigateway = boto3.client('apigateway')

TIMEOUT = 10
CONCURRENCY = 20


def build_domain_key_map():
    """Map each API Gateway custom domain name to its first associated API key value."""
    domain_key_map = {}

    # Fetch all usage plans and their associated API keys once
    usage_plan_keys = {}  # usagePlanId -> first key value
    plans_paginator = apigateway.get_paginator('get_usage_plans')
    for plans_page in plans_paginator.paginate():
        for plan in plans_page['items']:
            keys_paginator = apigateway.get_paginator('get_usage_plan_keys')
            for keys_page in keys_paginator.paginate(usagePlanId=plan['id']):
                for key in keys_page['items']:
                    detail = apigateway.get_api_key(apiKey=key['id'], includeValue=True)
                    usage_plan_keys.setdefault(plan['id'], detail['value'])

    # Build a map of (apiId, stage) -> usagePlanId
    stage_plan_map = {}
    plans_paginator = apigateway.get_paginator('get_usage_plans')
    for plans_page in plans_paginator.paginate():
        for plan in plans_page['items']:
            for api_stage in plan.get('apiStages', []):
                stage_plan_map[(api_stage['apiId'], api_stage['stage'])] = plan['id']

    # Match custom domain names to their API key via base path mappings
    domains_paginator = apigateway.get_paginator('get_domain_names')
    for page in domains_paginator.paginate():
        for domain in page['items']:
            domain_name = domain['domainName']
            try:
                mappings = apigateway.get_base_path_mappings(domainName=domain_name)
                for mapping in mappings['items']:
                    plan_id = stage_plan_map.get((mapping['restApiId'], mapping.get('stage', '')))
                    if plan_id and plan_id in usage_plan_keys:
                        domain_key_map[domain_name] = usage_plan_keys[plan_id]
                        break
            except Exception:
                pass

    return domain_key_map

# --- Async HTTP check ---
async def check(session, domain, api_key=""):
    headers = {"x-api-key": api_key} if api_key else {}

    for scheme in ("https", "http"):
        url = f"{scheme}://{domain}/ping"
        start = time.time()
        try:
            async with session.get(url, headers=headers, allow_redirects=True) as resp:
                latency = round((time.time() - start) * 1000, 2)
                return {
                    "domain": domain,
                    "status": resp.status,
                    "latency_ms": latency,
                    "up": resp.status < 500
                }
        except asyncio.TimeoutError:
            error = "timeout"
        except aiohttp.ClientConnectorError:
            error = "connection_refused"
        except Exception as e:
            error = type(e).__name__

    return {
        "domain": domain,
        "status": error,
        "latency_ms": None,
        "up": False
    }

# --- Fetch Route53 domains ---
def get_domains():
    domains = []

    zones_paginator = route53.get_paginator('list_hosted_zones')
    for zones_page in zones_paginator.paginate():
        for zone in zones_page['HostedZones']:
            records_paginator = route53.get_paginator('list_resource_record_sets')
            for records_page in records_paginator.paginate(HostedZoneId=zone['Id']):
                for r in records_page['ResourceRecordSets']:
                    if r['Type'] == 'A':
                        domains.append(r['Name'].rstrip('.'))

    return list(set(domains))  # dedupe

# --- Async runner ---
async def run_checks(domains, domain_key_map):
    connector = aiohttp.TCPConnector(limit=CONCURRENCY)
    timeout = aiohttp.ClientTimeout(total=TIMEOUT)

    async with aiohttp.ClientSession(connector=connector, timeout=timeout) as session:
        tasks = [check(session, d, domain_key_map.get(d, "")) for d in domains]
        return await asyncio.gather(*tasks)

# --- Lambda handler ---
def lambda_handler(event, context):
    domains = get_domains()
    domain_key_map = build_domain_key_map()

    domains = [d for d in domains if domain_key_map.get(d)]

    results = asyncio.run(run_checks(domains, domain_key_map))

    return {
        "statusCode": 200,
        "body": results
    }

if __name__ == "__main__":
    result = lambda_handler({}, {})
    print(result["body"])