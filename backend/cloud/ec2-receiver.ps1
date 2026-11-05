# ==========================================
# 1. Create EC2 instance
# ==========================================

aws ec2 run-instances `
    --profile floci `
    --image-id ami-amazonlinux2023 `
    --instance-type t2.micro `
    --count 1 `
    --key-name floci-key `
    --user-data file://setup.sh `
    --endpoint-url http://localhost.floci.io:4566 `
    --region us-east-1 `
    --no-sign-request `
    --no-cli-pager


# ==========================================
# 2. Authorize inbound HTTP traffic
# ==========================================

aws ec2 authorize-security-group-ingress `
    --profile floci `
    --endpoint-url http://localhost.floci.io:4566 `
    --region us-east-1 `
    --no-sign-request `
    --group-id sg-default-us-east-1 `
    --protocol tcp `
    --port 8000 `
    --cidr 127.0.0.1/32


# ==========================================
# 3. Check running Docker containers
# ==========================================

docker ps


# ==========================================
# 4. Connect to EC2 container
# Replace INSTANCE_ID with your new instance ID
# ==========================================

docker exec -it floci-ec2-INSTANCE_ID sh


# ==========================================
# 5. Check FastAPI server
# ==========================================

curl http://localhost:8000/