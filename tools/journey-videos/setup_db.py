"""Prepare a database for recording the Guided-journey videos (run with: python manage.py shell < setup_db.py).

Expects a fresh IPCM database loaded with `seed_demo --data <folder with Imam_Muslim_Master_Schedule.xlsx only>`, so the
4-month look-ahead is imported on screen. Video 0 then creates the project team on screen, so this script:
  * takes the Project Director, Project Controls Manager, Project Manager and the Procurement members off Imam Muslim
    Road (the demo role accounts of IMR are deactivated) and removes the people video 0 creates, if a previous run left them;
  * lets the system administrator sign in without the first-sign-in password change.
Never run it on a live database.
"""
from apps.accounts.models import User
from apps.core.models import Project

PEOPLE = ["adam.reed@aicc.example", "lena.park@aicc.example", "marco.silva@aicc.example", "nora.fischer@aicc.example", "sam.patel@aicc.example"]
OLD = ["project.director.imr@aicc.example", "project.controls.manager.imr@aicc.example", "project.manager.imr@aicc.example",
       "procurement.officer.imr@aicc.example", "procurement.engineer.imr@aicc.example"]

p = Project.objects.get(code="IMR")
User.objects.filter(email__in=PEOPLE).delete()
p.memberships.filter(role__in=["PD", "PCM", "PM"]).delete()
p.memberships.filter(role="SITE", department="Procurement").delete()
User.objects.filter(email__in=OLD).update(is_active=False)
User.objects.filter(email="system.administrator@aicc.example").update(must_change_password=False)
print("Ready: IMR —", p.activities.count(), "activities,", p.constraints.count(), "constraints; team without PD, PCM, PM or Procurement:",
      sorted(p.memberships.values_list("role", flat=True)))
