import csv
import os

FILE = "users.csv"

def register_user(u,p):
    if os.path.exists(FILE):
        with open(FILE,"r") as f:
            for row in csv.DictReader(f):
                if row["username"]==u:
                    return "exists"

    with open(FILE,"a",newline="") as f:
        writer = csv.writer(f)

        if os.stat(FILE).st_size == 0:
            writer.writerow(["username","password"])

        writer.writerow([u,p])

    return "success"


def check_login(u,p):
    if not os.path.exists(FILE):
        return "no_user"

    with open(FILE,"r") as f:
        for row in csv.DictReader(f):
            if row["username"]==u:
                if row["password"]==p:
                    return "success"
                else:
                    return "wrong_password"

    return "no_user"