// SPDX-License-Identifier: BSD-2-Clause
#pragma once
#include <KQuickConfigModule>
#include <QDBusMessage>
#include <QVariantMap>

// What org.freetnu.Update1 (tnu-updated) publishes, for the page in ui/main.qml.
class Update : public KQuickConfigModule
{
    Q_OBJECT
    Q_PROPERTY(QVariantMap info READ info NOTIFY changed)
    Q_PROPERTY(QString error READ error NOTIFY changed)
    Q_PROPERTY(bool italian READ italian CONSTANT)

public:
    Update(QObject *parent, const KPluginMetaData &data);
    QVariantMap info() const { return m_info; }
    QString error() const { return m_error; }
    bool italian() const;

    Q_INVOKABLE void check() { call(QStringLiteral("Check")); }
    Q_INVOKABLE void apply() { call(QStringLiteral("Apply")); }
    Q_INVOKABLE void reboot() { call(QStringLiteral("Reboot")); }

Q_SIGNALS:
    void changed();

private Q_SLOTS:
    void propertiesChanged(const QString &interface, const QVariantMap &values, const QStringList &invalid);

private:
    void call(const QString &method);
    void read(bool thenCheck);
    QVariantMap m_info;
    QString m_error;
};
