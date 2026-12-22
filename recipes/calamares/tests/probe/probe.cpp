/* Test helper: loaded into Calamares with QT_QPA_GENERIC_PLUGINS=tnuprobe, it
 * answers every connection to the local socket $TNU_PROBE with a JSON
 * description of the visible widgets. It only looks: the test clicks and types
 * with xdotool, like a user.
 *
 * SPDX-FileCopyrightText: 2026 The FreeTNU project
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#include <QAbstractButton>
#include <QAbstractItemView>
#include <QApplication>
#include <QComboBox>
#include <QGenericPlugin>
#include <QGroupBox>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QLocalServer>
#include <QLocalSocket>
#include <QProgressBar>
#include <QTextEdit>
#include <QTimer>

static QJsonArray rect(const QWidget* w, const QRect& r)
{
    const QPoint p = w->mapToGlobal(r.topLeft());
    return { p.x(), p.y(), r.width(), r.height() };
}

static QJsonObject describe(QWidget* w)
{
    QJsonObject o { { "class", w->metaObject()->className() },
                    { "name", w->objectName() },
                    { "enabled", w->isEnabled() },
                    { "focus", w->hasFocus() },
                    { "window", w->window()->metaObject()->className() },
                    { "active", w->isActiveWindow() },
                    { "rect", rect(w, w->rect()) },
                    // what is left after scrolling and overlapping
                    { "shown", rect(w, w->visibleRegion().boundingRect()) } };
    if (auto* l = qobject_cast<QLabel*>(w))
    {
        o["text"] = l->text();
        // text that does not fit
        if (l->pixmap().isNull() && l->wordWrap())
        {
            o["cut"] = l->heightForWidth(l->width()) > l->height();
        }
        else if (l->pixmap().isNull())
        {
            o["cut"] = l->sizeHint().width() > l->width();
        }
    }
    else if (auto* b = qobject_cast<QAbstractButton*>(w))
    {
        o["text"] = b->text();
        o["checked"] = b->isChecked();
        o["cut"] = !b->text().isEmpty() && b->minimumSizeHint().width() > b->width();
    }
    else if (auto* e = qobject_cast<QLineEdit*>(w))
    {
        o["text"] = e->text();
    }
    else if (auto* c = qobject_cast<QComboBox*>(w))
    {
        o["text"] = c->currentText();
    }
    else if (auto* g = qobject_cast<QGroupBox*>(w))
    {
        o["text"] = g->title();
    }
    else if (auto* t = qobject_cast<QTextEdit*>(w))
    {
        o["text"] = t->toPlainText();
    }
    else if (auto* p = qobject_cast<QProgressBar*>(w))
    {
        o["value"] = p->value();
        o["maximum"] = p->maximum();
    }
    else if (auto* v = qobject_cast<QAbstractItemView*>(w))
    {
        QJsonArray items;
        const auto* m = v->model();
        for (int i = 0; m && i < m->rowCount(v->rootIndex()); ++i)
        {
            const auto index = m->index(i, 0, v->rootIndex());
            items.append(QJsonObject { { "text", index.data().toString() },
                                       { "current", index == v->currentIndex() },
                                       { "rect", rect(v->viewport(), v->visualRect(index)) } });
        }
        o["items"] = items;
    }
    return o;
}

class Probe : public QObject
{
public:
    explicit Probe(const QString& path)
    {
        QLocalServer::removeServer(path);
        m_server.listen(path);
        connect(&m_server,
                &QLocalServer::newConnection,
                this,
                [this]
                {
                    auto* s = m_server.nextPendingConnection();
                    connect(s, &QLocalSocket::disconnected, s, &QObject::deleteLater);
                    QJsonArray widgets;
                    const auto all = QApplication::allWidgets();
                    for (auto* w : all)
                    {
                        if (w->isVisible())
                        {
                            widgets.append(describe(w));
                        }
                    }
                    s->write(QJsonDocument(widgets).toJson(QJsonDocument::Compact));
                    s->flush();
                    s->disconnectFromServer();
                });
    }

private:
    QLocalServer m_server;
};

class ProbePlugin : public QGenericPlugin
{
    Q_OBJECT
    Q_PLUGIN_METADATA(IID QGenericPluginFactoryInterface_iid FILE "probe.json")

public:
    QObject* create(const QString&, const QString&) override
    {
        const QString path = qEnvironmentVariable("TNU_PROBE");
        return path.isEmpty() ? new QObject : new Probe(path);
    }
};

#include "probe.moc"
