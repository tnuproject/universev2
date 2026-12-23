// SPDX-License-Identifier: BSD-2-Clause
#include "update.h"
#include <KPluginFactory>
#include <QDBusConnection>
#include <QDBusPendingCallWatcher>
#include <QDBusPendingReply>
#include <QDateTime>
#include <QLocale>

K_PLUGIN_CLASS_WITH_JSON(Update, "kcm_freetnu_update.json")

static const QString NAME = QStringLiteral("org.freetnu.Update1");
static const QString PATH = QStringLiteral("/org/freetnu/Update1");
static const QString PROPS = QStringLiteral("org.freedesktop.DBus.Properties");

Update::Update(QObject *parent, const KPluginMetaData &data)
    : KQuickConfigModule(parent, data)
{
    setButtons(NoAdditionalButton);
    QDBusConnection::systemBus().connect(NAME, PATH, PROPS, QStringLiteral("PropertiesChanged"), this, SLOT(propertiesChanged(QString, QVariantMap, QStringList)));
    read(true);
}

bool Update::italian() const
{
    return QLocale().language() == QLocale::Italian;
}

void Update::propertiesChanged(const QString &interface, const QVariantMap &values, const QStringList &)
{
    if (interface != NAME)
        return;
    for (auto it = values.cbegin(); it != values.cend(); ++it)
        m_info.insert(it.key(), it.value());
    m_error.clear();
    Q_EMIT changed();
}

void Update::read(bool thenCheck)
{
    QDBusMessage m = QDBusMessage::createMethodCall(NAME, PATH, PROPS, QStringLiteral("GetAll"));
    m << NAME;
    auto *w = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(m), this);
    connect(w, &QDBusPendingCallWatcher::finished, this, [this, thenCheck](QDBusPendingCallWatcher *w) {
        QDBusPendingReply<QVariantMap> r = *w;
        w->deleteLater();
        if (r.isError()) {
            m_error = r.error().message();
            Q_EMIT changed();
            return;
        }
        m_info = r.value();
        Q_EMIT changed();
        // look by itself when nobody has for an hour
        const QString state = m_info.value(QStringLiteral("State")).toString();
        const qint64 last = m_info.value(QStringLiteral("LastCheck")).toLongLong();
        if (thenCheck && state != QLatin1String("installing") && state != QLatin1String("checking") && state != QLatin1String("done")
            && QDateTime::currentSecsSinceEpoch() - last > 3600)
            check();
    });
}

void Update::call(const QString &method)
{
    auto *w = new QDBusPendingCallWatcher(QDBusConnection::systemBus().asyncCall(QDBusMessage::createMethodCall(NAME, PATH, NAME, method)), this);
    connect(w, &QDBusPendingCallWatcher::finished, this, [this](QDBusPendingCallWatcher *w) {
        m_error = w->isError() ? w->error().message() : QString();
        w->deleteLater();
        Q_EMIT changed();
    });
}

#include "moc_update.cpp"
#include "update.moc"
