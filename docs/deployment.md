# Deploy warmlink-dev (ap-south-1)

Needs AWS credentials, SAM CLI and Python 3.12. From the repository root:

1. Create the two secrets once:

       aws ssm put-parameter --region ap-south-1 --type SecureString --name /warmlink/jwt-secret \
         --value "$(python -c 'import secrets;print(secrets.token_urlsafe(48))')"
       aws ssm put-parameter --region ap-south-1 --type SecureString --name /warmlink/demo-access-code \
         --value 'choose-a-code'

2. Deploy:

       python scripts/gen_enums.py --check
       cd infrastructure
       sam build
       sam deploy --guided --stack-name warmlink-dev --region ap-south-1 --capabilities CAPABILITY_IAM

   SAM asks about functions without authorization: answer yes (the JWT check is in code).

3. The `ApiUrl` output already ends in /api/v1. Run the curl commands in api.md with `API=<ApiUrl>`.

When Bedrock is ready, redeploy with BedrockModelId, BedrockModelArn and AiMode=bedrock. An
inference-profile model also needs the underlying foundation-model ARNs in the policy.
