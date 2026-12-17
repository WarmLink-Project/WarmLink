# Deploy warmlink-dev (ap-south-1)

Needs AWS credentials, SAM CLI and Python 3.12. From the repository root:

1. Create the two secrets once:

       aws ssm put-parameter --region ap-south-1 --type SecureString --name /warmlink/jwt-secret \
         --value "$(python -c 'import secrets;print(secrets.token_urlsafe(48))')"
       aws ssm put-parameter --region ap-south-1 --type SecureString --name /warmlink/demo-access-code \
         --value 'choose-a-code'

2. Build the SciPy layer (needs internet, works on Windows too) and deploy:

       python scripts/gen_enums.py --check
       python scripts/build_scipy_layer.py
       cd infrastructure
       sam build
       sam deploy --guided --stack-name warmlink-dev --region ap-south-1 --capabilities CAPABILITY_IAM

   SAM asks about functions without authorization: answer yes (the JWT check is in code).

3. The `ApiUrl` output already ends in /api/v1. Run the curl commands in api.md with `API=<ApiUrl>`.

Seed the demo data (stock is required for donations and allocation):

       set REQUESTS_TABLE=warmlink-dev-requests   (and the other seven, same pattern; see .env.example)
       python scripts/seed_demo_data.py --dry-run
       python scripts/seed_demo_data.py

When Bedrock is ready, redeploy with `--parameter-overrides BedrockModelId=<id> BedrockModelArn=<arn> BedrockRegion=<region> AiMode=bedrock`. An
inference-profile model also needs the underlying foundation-model ARNs in the policy.
