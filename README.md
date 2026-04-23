# 1. Build the Lambda zip
chmod +x build.sh && ./build.sh

# 2. Deploy
cd terraform
terraform init
terraform apply