# Online Shopping Application (Flask + MySQL)

A beginner-friendly demo store with product listing, session cart, checkout, and order storage.

## Project files
- `app.py` — Flask application and MySQL table initialization
- `templates/` — web pages
- `Dockerfile` — builds the Python application image
- `docker-compose.yml` — easiest local Docker run
- `k8s/mysql-*.yml` — MySQL secret, persistent volume, deployment, service
- `k8s/python-*.yml` — Python deployment, service, and OpenShift route

## Run locally with Docker Compose
From this folder:
```bash
docker compose up --build
```
Open `http://localhost:5000`. Stop with `Ctrl+C`, then optionally run `docker compose down`.

## Build the application image
```bash
docker build -t online-shop:1.0 .
```

## Deploy to Kubernetes / OpenShift
1. Build and push the image to a registry accessible by your cluster:
```bash
docker build -t YOUR_REGISTRY/online-shop:latest .
docker push YOUR_REGISTRY/online-shop:latest
```
2. Edit `k8s/python-deployment.yml` and replace `YOUR_REGISTRY/online-shop:latest` with your image.
3. Log in and select your project/namespace:
```bash
oc login <cluster-url>
oc project <project-name>
```
4. Apply MySQL resources first:
```bash
oc apply -f k8s/mysql-secret.yml
oc apply -f k8s/mysql-pvc.yml
oc apply -f k8s/mysql-deployment.yml
oc apply -f k8s/mysql-service.yml
```
5. Wait for MySQL:
```bash
oc rollout status deployment/mysql
```
6. Deploy the Python app and expose it:
```bash
oc apply -f k8s/python-deployment.yml
oc apply -f k8s/python-service.yml
oc apply -f k8s/python-route.yml
oc rollout status deployment/online-shop
oc get route online-shop
```
Open the HOST/URL shown by `oc get route online-shop`.

## Important notes
- Change all sample passwords and `SECRET_KEY` before using this beyond a local demo.
- The sample `mysql-pvc.yml` requests 2Gi; your cluster must have a default StorageClass or a suitable PV.
- On OpenShift, use an image registry your cluster can pull from. If the cluster blocks external registries, push to its internal registry.
- The route manifest is OpenShift-specific. For vanilla Kubernetes, use an Ingress or `kubectl port-forward svc/online-shop 5000:5000`.
- This is a learning/demo application, not production-ready payment software. It does not collect card details or integrate a payment gateway.
- If using a restrictive OpenShift security policy, use a MySQL image/configuration compatible with the cluster's allowed UID and storage permissions.
