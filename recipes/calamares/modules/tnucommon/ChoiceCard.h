/* === FreeTNU modules for Calamares ===
 *
 *   SPDX-FileCopyrightText: 2026 The FreeTNU project
 *   SPDX-License-Identifier: GPL-3.0-or-later
 *
 * A choice drawn as a card: a radio button or a check box with a title, a
 * description, an optional note and a short text on the right. The whole
 * card is clickable. The colours come from the branding's stylesheet.qss
 * (#tnuCard and its properties "selected" and "unusable").
 */
#ifndef TNUCOMMON_CHOICECARD_H
#define TNUCOMMON_CHOICECARD_H

#include <QAbstractButton>
#include <QCheckBox>
#include <QFrame>
#include <QHBoxLayout>
#include <QLabel>
#include <QMouseEvent>
#include <QRadioButton>
#include <QScrollArea>
#include <QStyle>
#include <QVBoxLayout>

namespace Tnu
{

class ChoiceCard : public QFrame
{
public:
    enum Kind
    {
        Radio,
        Check
    };

    ChoiceCard(Kind kind, const QString& title, QWidget* parent = nullptr)
        : QFrame(parent)
    {
        setObjectName(QStringLiteral("tnuCard"));
        setProperty("selected", false);
        setProperty("unusable", false);
        setFrameShape(QFrame::StyledPanel);
        setSizePolicy(QSizePolicy::Expanding, QSizePolicy::Maximum);

        if (kind == Radio)
        {
            m_button = new QRadioButton(this);
        }
        else
        {
            m_button = new QCheckBox(this);
        }
        // '&' would become a mnemonic
        m_button->setText(QString(title).replace(QLatin1Char('&'), QStringLiteral("&&")));
        m_button->setObjectName(QStringLiteral("tnuCardButton"));

        m_trailing = new QLabel(this);
        m_trailing->setObjectName(QStringLiteral("tnuCardTrailing"));
        m_trailing->hide();

        auto* top = new QHBoxLayout;
        top->addWidget(m_button, 1);
        top->addWidget(m_trailing);

        m_layout = new QVBoxLayout(this);
        m_layout->setContentsMargins(12, 8, 12, 8);
        m_layout->setSpacing(2);
        m_layout->addLayout(top);

        connect(m_button, &QAbstractButton::toggled, this, [this](bool on) { setFlag("selected", on); });
    }

    QAbstractButton* button() const { return m_button; }

    void setTrailing(const QString& text)
    {
        m_trailing->setText(text);
        m_trailing->setVisible(!text.isEmpty());
    }

    /// Adds a line of text below the title; @p name selects its style
    void addLine(const QString& text, const char* name = "tnuCardDetail")
    {
        if (text.isEmpty())
        {
            return;
        }
        auto* l = new QLabel(this);
        l->setObjectName(QLatin1String(name));
        l->setTextFormat(Qt::PlainText);
        l->setText(text);
        l->setWordWrap(true);
        l->setIndent(24);
        m_layout->addWidget(l);
    }

    /// The choice cannot be made: it stays readable, with the reason
    void setUnusable(const QString& reason)
    {
        m_button->setEnabled(false);
        setFlag("unusable", true);
        addLine(reason, "tnuCardReason");
    }

    /// The choice is made already and cannot be changed
    void setFixed(bool on)
    {
        m_button->setChecked(on);
        m_button->setEnabled(false);
    }

protected:
    void mouseReleaseEvent(QMouseEvent* e) override
    {
        if (e->button() == Qt::LeftButton && rect().contains(e->position().toPoint()) && m_button->isEnabled())
        {
            m_button->setFocus(Qt::MouseFocusReason);
            m_button->click();
        }
        QFrame::mouseReleaseEvent(e);
    }
    void mousePressEvent(QMouseEvent* e) override { e->accept(); }

private:
    void setFlag(const char* name, bool on)
    {
        setProperty(name, on);
        const auto widgets = findChildren<QWidget*>();
        style()->unpolish(this);
        style()->polish(this);
        for (auto* w : widgets)
        {
            w->style()->unpolish(w);
            w->style()->polish(w);
        }
        update();
    }

    QAbstractButton* m_button = nullptr;
    QLabel* m_trailing = nullptr;
    QVBoxLayout* m_layout = nullptr;
};

/// A vertical, scrollable list of cards and headings
class CardList : public QScrollArea
{
public:
    explicit CardList(QWidget* parent = nullptr)
        : QScrollArea(parent)
    {
        setObjectName(QStringLiteral("tnuCardList"));
        setWidgetResizable(true);
        setFrameShape(QFrame::NoFrame);
        setHorizontalScrollBarPolicy(Qt::ScrollBarAlwaysOff);
        clear();
    }

    /// Removes everything
    void clear()
    {
        auto* w = new QWidget;
        w->setObjectName(QStringLiteral("tnuCardListContents"));
        m_layout = new QVBoxLayout(w);
        m_layout->setContentsMargins(0, 0, 6, 0);
        m_layout->setSpacing(8);
        m_layout->addStretch(1);
        setWidget(w);  // deletes the previous one
    }

    void add(QWidget* w) { m_layout->insertWidget(m_layout->count() - 1, w); }

    void addText(const QString& text, const char* name)
    {
        auto* l = new QLabel;
        l->setObjectName(QLatin1String(name));
        l->setText(text);
        l->setWordWrap(true);
        add(l);
    }

private:
    QVBoxLayout* m_layout = nullptr;
};

/// A label for the head of a page
inline QLabel* pageLabel(const char* name, QWidget* parent)
{
    auto* l = new QLabel(parent);
    l->setObjectName(QLatin1String(name));
    l->setWordWrap(true);
    return l;
}

}  // namespace Tnu

#endif
