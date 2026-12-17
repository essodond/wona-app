"""Tâches asynchrones exécutées par le worker django-tasks-db en production."""

from django.tasks import task

from core import push, sms


@task
def envoyer_sms_tache(telephone, message):
    return sms.envoyer_sms(telephone, message)


@task
def envoyer_push_tache(notification_id):
    push.envoyer_notification_push_par_id(notification_id)


@task
def traiter_recus_push_tache():
    return push.traiter_recus_push()
