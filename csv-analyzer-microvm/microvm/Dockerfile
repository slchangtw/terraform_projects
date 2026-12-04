FROM public.ecr.aws/lambda/microvms:al2023-minimal
RUN dnf install -y python3.12 python3.12-pip && dnf clean all
WORKDIR /app
COPY requirements.txt .
RUN python3.12 -m pip install --no-cache-dir -r requirements.txt
COPY app.py .
COPY libs ./libs
EXPOSE 8080 9000
CMD ["python3.12", "app.py"]
