for f in *.tar; do
  echo "Loading $f"
  docker load -i "$f"
done
