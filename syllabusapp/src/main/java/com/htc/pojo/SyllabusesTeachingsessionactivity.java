package com.htc.pojo;

import jakarta.persistence.Basic;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Lob;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;
import jakarta.persistence.Temporal;
import jakarta.persistence.TemporalType;
import java.io.Serializable;
import java.util.Date;

@Entity
@Table(name = "syllabuses_teachingsessionactivity")
public class SyllabusesTeachingsessionactivity implements Serializable {

    private static final long serialVersionUID = 1L;

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Basic(optional = false)
    @Column(name = "id")
    private Long id;

    @JoinColumn(name = "teaching_session_id", referencedColumnName = "id")
    @ManyToOne(optional = false)
    private SyllabusesTeachingsession teachingSessionId;

    @Basic(optional = false)
    @Column(name = "name", length = 150)
    private String name;

    @Lob
    @Column(name = "content")
    private String content;

    @Basic(optional = false)
    @Column(name = "hours")
    private double hours;

    @Basic(optional = false)
    @Column(name = "position")
    private int position;

    @Basic(optional = false)
    @Column(name = "created_date")
    @Temporal(TemporalType.TIMESTAMP)
    private Date createdDate;

    public SyllabusesTeachingsessionactivity() {
    }

    public SyllabusesTeachingsessionactivity(Long id) {
        this.id = id;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public SyllabusesTeachingsession getTeachingSessionId() {
        return teachingSessionId;
    }

    public void setTeachingSessionId(SyllabusesTeachingsession teachingSessionId) {
        this.teachingSessionId = teachingSessionId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public int getPosition() {
        return position;
    }

    public void setPosition(int position) {
        this.position = position;
    }

    public String getContent() {
        return content;
    }

    public void setContent(String content) {
        this.content = content;
    }

    public double getHours() {
        return hours;
    }

    public void setHours(double hours) {
        this.hours = hours;
    }

    public Date getCreatedDate() {
        return createdDate;
    }

    public void setCreatedDate(Date createdDate) {
        this.createdDate = createdDate;
    }

    @Override
    public int hashCode() {
        return id != null ? id.hashCode() : 0;
    }

    @Override
    public boolean equals(Object object) {
        if (!(object instanceof SyllabusesTeachingsessionactivity)) {
            return false;
        }
        SyllabusesTeachingsessionactivity other = (SyllabusesTeachingsessionactivity) object;
        return (this.id != null || other.id == null) && (this.id == null || this.id.equals(other.id));
    }

    @Override
    public String toString() {
        return "com.htc.pojo.SyllabusesTeachingsessionactivity[ id=" + id + " ]";
    }
}
